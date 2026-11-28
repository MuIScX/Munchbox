# Deploying MunchBox on AWS (Learner Lab)

The whole environment is described by one CloudFormation template:
[`deploy/aws/munchbox-stack.yaml`](../deploy/aws/munchbox-stack.yaml).
It only uses the pre-created **LabInstanceProfile / LabRole**, so it works in
an AWS Academy Learner Lab account (no IAM resources are created).

## What gets created

| Layer | Resources |
|---|---|
| Network | VPC `10.20.0.0/16`; 2 public subnets (ALB + app) and 2 isolated data subnets in two AZs; Internet Gateway |
| Edge | Application Load Balancer (HTTP :80, 600 s idle timeout) with rules `/api/*` → backend, `/intake/*` → intake, default → frontend |
| Compute | **Web ASG** (2–4 × t3.medium, CPU target tracking 50 %) running frontend + backend + intake containers; **Worker ASG** (exactly 1, self-healing) running the forecast scheduler |
| Data | RDS MySQL 8, db.t3.micro, **Multi-AZ**, encrypted gp3, daily backups |
| Security | 3 security groups (ALB → app → DB chain), Secrets Manager for DB password / JWT key / intake API key, IMDSv2 required, no SSH (Session Manager only) |
| Delivery | 3 ECR repositories (scan on push); a one-shot **builder** EC2 that clones the repo, builds and pushes images, and terminates (app instances wait until the images exist in ECR) |
| Operations | CloudWatch Logs group (container logs via `awslogs`), ALB 5xx alarm, RDS CPU alarm, detailed monitoring on web instances |

## Steps

1. **Start Lab** in AWS Academy, wait for the green dot, open the AWS console (region `us-east-1`).
2. *CloudFormation → Create stack → With new resources → Upload a template file* → choose
   `deploy/aws/munchbox-stack.yaml`.
3. Stack name `munchbox`. Keep the default parameters, or set `DBMultiAZ=false` to save credits.
4. Acknowledge and **Submit**. Creation takes about 20–25 minutes; most of that is
   RDS Multi-AZ and the image build (app instances wait until their images are in ECR).
5. Open the **Outputs** tab:
   * `AppURL`: the web application (register a restaurant, then log in)
   * `ApiHealth`: should return `{"status":"ok","database":true}`
   * `IntakeEndpoint` + `IntakeApiKeySecret`: for POS / scanner integration
6. To save credits afterwards, delete the stack. Everything is removed, including the ECR images and the DB.

## Redeploying a new version

Push to the `aws-deploy` branch, then run in CloudShell:

```bash
curl -sLO https://raw.githubusercontent.com/MuIScX/Munchbox/aws-deploy/deploy/aws/redeploy.sh
bash redeploy.sh munchbox "frontend"        # or "backend frontend intake"
```

It starts a temporary builder EC2 that builds and pushes the chosen images,
then replaces the web instances one at a time. Each is removed gracefully
(deregister → 30 s drain → terminate), and the next one goes only after the
ASG is back to full healthy capacity, so the site stays up.
`StartInstanceRefresh` would be simpler, but the Learner Lab service control
policy denies it.

## Testing resilience

| Test | How | Expected |
|---|---|---|
| Instance failure | EC2 → terminate one `munchbox-web` instance | ALB stops routing to it within ~30 s; the site stays up; the ASG launches a replacement |
| Worker failure | terminate `munchbox-worker` | ASG replaces it; the scheduler resumes and re-syncs schedules from RDS |
| Scale out | run a forecast for many ingredients, or load-test `/api/health` | Average CPU > 50 % adds instances (up to 4) |
| DB fail-over | RDS → *Reboot with failover* | The DNS endpoint flips to the standby in 1–2 min; `pool_pre_ping` reconnects |
