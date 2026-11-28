"""Generate the architecture diagrams used in docs/ and the project report.

    python docs/diagrams/make_diagrams.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).parent
INK = "#1f2933"
MUTED = "#52606d"
C = {
    "user": "#e3f2fd", "edge": "#fff3e0", "app": "#e8f5e9", "data": "#f3e5f5",
    "ops": "#eceff1", "vpc": "#f7fbff", "az": "#ffffff", "pub": "#eef8ee", "priv": "#f6effa",
}


def canvas(w, h, title):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, w * 10)
    ax.set_ylim(0, h * 10)
    ax.axis("off")
    ax.text(w * 5, h * 10 - 0.5, title, ha="center", va="top", fontsize=15, fontweight="bold", color=INK)
    return fig, ax


def box(ax, x, y, w, h, label, fc, sub=None, fs=10, bold=True, ec=INK, ls="-", lw=1.2, r=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, ls=ls))
    if sub:
        ax.text(x + w / 2, y + h / 2 + 1.4, label, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color=INK)
        ax.text(x + w / 2, y + h / 2 - 1.8, sub, ha="center", va="center", fontsize=fs - 2.5, color=MUTED)
    else:
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color=INK)
    return (x, y, w, h)


def region(ax, x, y, w, h, label, fc, ec=MUTED, ls="--", bottom_label=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5",
                                fc=fc, ec=ec, lw=1.1, ls=ls))
    if bottom_label:
        ax.text(x + 1.2, y + 1.0, label, ha="left", va="bottom", fontsize=9, fontweight="bold", color=MUTED)
        return
    ax.text(x + 1.2, y + h - 1.2, label, ha="left", va="top", fontsize=9, fontweight="bold", color=MUTED)


def arrow(ax, p, q, label=None, both=False, color=INK, off=(0, 1.2), fs=7.5, rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="<|-|>" if both else "-|>", mutation_scale=11,
                                 color=color, lw=1.1, connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], label, ha="center",
                va="center", fontsize=fs, color=MUTED,
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def top(b):
    return (b[0] + b[2] / 2, b[1] + b[3])


def bottom(b):
    return (b[0] + b[2] / 2, b[1])


def left(b):
    return (b[0], b[1] + b[3] / 2)


def right(b):
    return (b[0] + b[2], b[1] + b[3] / 2)


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ───────────────────────── 1. Conceptual ─────────────────────────
def conceptual():
    fig, ax = canvas(12, 6.9, "MunchBox — Conceptual Architecture")
    owner = box(ax, 1, 45, 25, 9, "Restaurant owner", C["user"], "dashboard, reports, settings")
    staff = box(ax, 1, 29, 25, 9, "Kitchen / floor staff", C["user"], "stock counts, sales")
    pos = box(ax, 1, 11, 25, 9, "POS / receipt scanner", C["user"], "sends sales automatically")

    region(ax, 32, 6, 57, 56, "MunchBox platform", "#fbfcfd")
    caps = [("Inventory\nmanagement", 35, 44), ("Menu &\nrecipes", 53, 44), ("Sales\nrecording", 71, 44),
            ("Demand\nforecasting", 35, 28), ("Reports &\naccuracy", 53, 28), ("Staff &\naccess control", 71, 28)]
    for label, x, y in caps:
        box(ax, x, y, 15, 11, label, C["app"], fs=9.5)
    box(ax, 44, 10, 34, 11, "Restaurant data", C["data"], "stock, recipes, sales history, forecasts")
    sched = box(ax, 95, 28, 23, 11, "Scheduled\nforecast runs", C["ops"], fs=9.5)

    arrow(ax, right(owner), (35, 49.5), "web UI", off=(0, 1.8))
    arrow(ax, right(staff), (35, 33.5), "web UI", off=(0, 1.8))
    arrow(ax, right(pos), (44, 15.5), "sales API", off=(3, 1.8))
    arrow(ax, left(sched), (86, 33.5), "every N days", off=(0.5, 1.8))
    ax.text(60, 2, "Goal: restaurants buy the right amount of each ingredient: less waste, fewer stock-outs.",
            ha="center", fontsize=9.5, style="italic", color=MUTED)
    save(fig, "01-conceptual.png")


# ───────────────────────── 2. Logical ─────────────────────────
def logical():
    fig, ax = canvas(12, 8.2, "MunchBox — Logical Architecture (three tiers)")
    browser = box(ax, 8, 67, 26, 7, "Web browser", C["user"])
    pos = box(ax, 86, 67, 26, 7, "POS / scanner client", C["user"])
    box(ax, 22, 52, 76, 8, "Load balancer (path routing)", C["edge"],
        "/*  →  web UI       /api/*  →  core API       /intake/*  →  intake API", fs=10)

    region(ax, 4, 22, 112, 26, "Application tier (stateless, scales horizontally)", "#fbfdfb", bottom_label=True)
    fe = box(ax, 8, 29, 24, 13, "Web UI", C["app"], "Next.js 16")
    api = box(ax, 36, 29, 26, 13, "Core API", C["app"], "FastAPI · JWT\nBayesian forecaster (PyMC)")
    intake = box(ax, 66, 29, 22, 13, "Intake API", C["app"], "FastAPI · API key")
    box(ax, 92, 29, 21, 13, "Scheduler worker", C["app"], "APScheduler (1 copy)")

    region(ax, 4, 2, 112, 17, "Data tier", "#fcf9fd")
    box(ax, 24, 4, 40, 9, "Relational database", C["data"], "MySQL 8 (10 tables)")
    box(ax, 70, 4, 30, 9, "Secret store", C["data"], "DB password · JWT key · API key")

    arrow(ax, bottom(browser), (34, 60), "HTTP", off=(-4.5, 0))
    arrow(ax, bottom(pos), (86, 60), "HTTP + X-API-Key", off=(8, 0))
    arrow(ax, (30, 52), top(fe))
    arrow(ax, (52, 52), top(api))
    arrow(ax, (75, 52), top(intake))
    arrow(ax, (46, 29), (40, 13), "SQL", off=(-3.5, -1))
    arrow(ax, (74, 29), (58, 13), "SQL", off=(3, -1))
    arrow(ax, (97, 29), (62, 12), "SQL", off=(10, 0), rad=-0.12)
    ax.add_patch(FancyArrowPatch((108, 29), (95, 13), arrowstyle="-|>", mutation_scale=11, color=MUTED,
                                 lw=1.0, ls="--"))
    ax.text(108.5, 9, "read at\nstart-up by\nall services", ha="center", va="center", fontsize=7,
            color=MUTED, bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))
    save(fig, "02-logical.png")


# ───────────────────────── 3. Physical (AWS) ─────────────────────────
def physical():
    fig, ax = canvas(14, 10.4, "MunchBox — Physical Architecture on AWS (us-east-1)")
    users = box(ax, 50, 89, 40, 7, "Users and POS devices (Internet)", C["user"], fs=10)
    region(ax, 3, 0, 104, 85, "Region us-east-1", "#ffffff", ec=INK, ls="-")
    region(ax, 6, 6.5, 98, 71.5, "VPC 10.20.0.0/16", C["vpc"], ec="#1565c0")
    igw = box(ax, 61, 74, 18, 5, "Internet Gateway", C["edge"], fs=8.5)
    box(ax, 14, 63, 82, 8, "Application Load Balancer (both AZs, idle timeout 600 s)", C["edge"],
        "/ → :3000 frontend      /api/* → :8001 API      /intake/* → :8002 intake", fs=9.5)

    for i, x in enumerate([9, 57]):
        region(ax, x, 8, 44, 53, "Availability Zone " + "AB"[i], C["az"], ec="#90a4ae", bottom_label=True)
        region(ax, x + 2, 29, 40, 29, f"Public subnet 10.20.{i + 1}.0/24", C["pub"], ec="#66bb6a")
        if i == 0:
            box(ax, x + 4, 34, 17, 13, "Worker EC2", "#d7efd9", "scheduler\nASG of exactly 1", fs=9)
            box(ax, x + 23, 34, 17, 13, "Web EC2", C["app"], "t3.medium\nfrontend · api · intake", fs=9)
        else:
            box(ax, x + 4, 34, 17, 13, "Web EC2", C["app"], "t3.medium\nfrontend · api · intake", fs=9)
            box(ax, x + 23, 34, 17, 13, "Web EC2", C["app"], "added on scale-out\n(2 → 4)", fs=9, ls="--")
        region(ax, x + 2, 12.5, 40, 14, f"Isolated data subnet 10.20.1{i + 1}.0/24", C["priv"], ec="#ab47bc",
               bottom_label=True)
        box(ax, x + 6, 17, 32, 8, "RDS MySQL " + ("primary" if i == 0 else "standby"), C["data"],
            "db.t3.micro · encrypted · db-sg" if i == 0 else "synchronous copy, automatic fail-over", fs=9)
    ax.annotate("", xy=(63, 21), xytext=(47, 21), arrowprops=dict(arrowstyle="<|-|>", color="#8e24aa", lw=1.3))
    ax.text(55, 23.2, "Multi-AZ\nreplication", ha="center", fontsize=7, color="#8e24aa")
    ax.text(55, 4.4, "Web Auto Scaling group: min 2 / max 4 across both AZs, CPU target tracking 50 %, "
                     "ELB health checks", ha="center", va="center", fontsize=8.5, color="#2e7d32",
            fontweight="bold")
    ax.text(55, 2.2, "Security groups: alb-sg (HTTP 80 from the Internet) → app-sg (only from alb-sg) → "
                     "db-sg (MySQL 3306 only from app-sg)", ha="center", va="center", fontsize=8, color=MUTED)

    region(ax, 109, 0, 29, 85, "Regional services", "#fafafa", ec=INK, ls="-")
    svcs = [("Amazon ECR", "3 image repositories"), ("Secrets Manager", "db / jwt / intake key"),
            ("CloudWatch", "logs · alarms · metrics"), ("CloudFormation", "whole stack as code"),
            ("Builder EC2", "one-shot image build"), ("Systems Manager", "Session Manager, no SSH")]
    for k, (n, s) in enumerate(svcs):
        box(ax, 111, 69 - k * 12.5, 25, 9.5, n, C["ops"], s, fs=9)

    arrow(ax, bottom(users), top(igw), "HTTP :80", off=(5, 0))
    arrow(ax, bottom(igw), (70, 71))
    arrow(ax, (40.5, 63), (40.5, 47))
    arrow(ax, (69.5, 63), (69.5, 47))
    arrow(ax, (88.5, 63), (88.5, 47), color=MUTED)
    arrow(ax, (37, 34), (31, 25))
    arrow(ax, (21, 34), (24, 25))
    arrow(ax, (66, 34), (37, 25), rad=0.12)
    save(fig, "03-physical-aws.png")


# ───────────────────────── 4. Deployment pipeline ─────────────────────────
def deployment():
    fig, ax = canvas(13.4, 3.3, "MunchBox — Deployment Flow on AWS Learner Lab")
    y = 9
    steps = [
        ("GitHub", "branch aws-deploy", C["user"]),
        ("CloudFormation", "munchbox-stack.yaml", C["edge"]),
        ("Builder EC2", "git clone → docker build", C["ops"]),
        ("Amazon ECR", "backend · frontend · intake", C["data"]),
        ("Auto Scaling", "web (2–4) + worker (1)", C["app"]),
        ("Load balancer", "health checks pass", C["edge"]),
    ]
    bw, gap = 19.5, 3.0
    boxes = []
    for i, (n, s, c) in enumerate(steps):
        boxes.append(box(ax, 1 + i * (bw + gap), y, bw, 11, n, c, s, fs=9.5))
    for a, b in zip(boxes, boxes[1:]):
        arrow(ax, right(a), left(b))
    notes = ["1. Upload the template\nto CloudFormation", "2. VPC, ALB, RDS, secrets\nand ECR are created",
             "3. Builds 3 images, pushes\nthem, then terminates", "4. Images tagged\n:latest and :git-sha",
             "5. Instances wait for images,\nread secrets, start containers",
             "6. Targets healthy:\nthe app is live at AppURL"]
    for i, t in enumerate(notes):
        ax.text(1 + i * (bw + gap) + bw / 2, y - 2, t, ha="center", va="top", fontsize=7.6, color=MUTED)
    ax.text(67, 24.5, "CloudFormation generates the DB password, JWT key and intake API key in Secrets Manager; "
                    "no secret is stored in Git.", ha="center", fontsize=8.5, style="italic", color=MUTED)
    save(fig, "04-deployment.png")


if __name__ == "__main__":
    conceptual()
    logical()
    physical()
    deployment()
    print("diagrams written to", OUT)
