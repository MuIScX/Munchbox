#!/bin/bash
# Rebuild images from the stack's git branch and roll them out with zero downtime.
# Run in AWS CloudShell:   bash redeploy.sh [stack-name] ["backend frontend intake"]
set -euo pipefail
STACK=${1:-munchbox}
SERVICES=${2:-"backend frontend intake"}
REGION=${AWS_REGION:-us-east-1}

res()   { aws cloudformation describe-stack-resource --stack-name "$STACK" --logical-resource-id "$1" --query StackResourceDetail.PhysicalResourceId --output text; }
param() { aws cloudformation describe-stacks --stack-name "$STACK" --query "Stacks[0].Parameters[?ParameterKey=='$1'] | [0].[ResolvedValue || ParameterValue]" --output text; }

SUBNET=$(res PublicSubnetA); SG=$(res AppSG)
AMI=$(param LatestAmiId); PROFILE=$(param InstanceProfileName)
REPO=$(param GitRepoUrl); BRANCH=$(param GitBranch)
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY=$ACCOUNT.dkr.ecr.$REGION.amazonaws.com

USERDATA=$(cat <<EOF
#!/bin/bash
exec > >(tee /var/log/munchbox-build.log) 2>&1
dnf install -y docker git
trap 'shutdown -h now' EXIT
set -eo pipefail
systemctl start docker
aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $REGISTRY
git clone --depth 1 --branch $BRANCH $REPO /src
cd /src
TAG=\$(git rev-parse --short HEAD)
for svc in $SERVICES; do
  docker build -t $REGISTRY/$STACK/\$svc:\$TAG -t $REGISTRY/$STACK/\$svc:latest ./\$svc
  docker push --all-tags $REGISTRY/$STACK/\$svc
done
echo "BUILD_OK \$TAG"
EOF
)

echo "Starting builder for: $SERVICES (branch $BRANCH)"
ID=$(aws ec2 run-instances --image-id "$AMI" --instance-type t3.large --subnet-id "$SUBNET" \
  --security-group-ids "$SG" --iam-instance-profile Name="$PROFILE" \
  --instance-initiated-shutdown-behavior terminate --metadata-options HttpTokens=required \
  --block-device-mappings 'DeviceName=/dev/xvda,Ebs={VolumeSize=30,VolumeType=gp3}' \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$STACK-rebuilder}]" \
  --user-data "$USERDATA" --query 'Instances[0].InstanceId' --output text)
echo "Builder $ID running; waiting for it to finish (≈ 5–10 min)…"
# (the built-in instance-terminated waiter aborts while the instance is still "pending")
until [ "$(aws ec2 describe-instances --instance-ids "$ID" --query 'Reservations[0].Instances[0].State.Name' --output text)" = terminated ]; do sleep 20; done
for svc in $SERVICES; do
  aws ecr describe-images --repository-name "$STACK/$svc" --image-ids imageTag=latest \
    --query 'imageDetails[0].[repositoryName,imagePushedAt,imageTags[0]]' --output text
done

# Rolling replacement. (StartInstanceRefresh is denied by the Learner Lab SCP, so the
# old instances are removed gracefully: deregister -> drain -> terminate, a few at a time.)
ASG="$STACK-web-asg"
healthy() { aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG"   --query "length(AutoScalingGroups[0].Instances[?LifecycleState=='InService'&&HealthStatus=='Healthy'])" --output text; }
DESIRED=$(aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --query 'AutoScalingGroups[0].DesiredCapacity' --output text)
OLD=$(aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --query 'AutoScalingGroups[0].Instances[].InstanceId' --output text)
echo "Rolling out to $DESIRED web instances, replacing: $OLD"
for id in $OLD; do
  aws autoscaling terminate-instance-in-auto-scaling-group --instance-id "$id"     --no-should-decrement-desired-capacity --query Activity.Description --output text
  sleep 90
  until [ "$(healthy)" -ge "$DESIRED" ]; do sleep 15; done
done
echo "Done: all web instances run the new images."
