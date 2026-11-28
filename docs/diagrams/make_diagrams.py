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
    ax.set_ylim(0, h * 10 + 8)
    ax.axis("off")
    ax.text(w * 5, h * 10 + 6, title, ha="center", va="top", fontsize=15, fontweight="bold", color=INK)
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


def region(ax, x, y, w, h, label, fc, ec=MUTED, ls="--"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5",
                                fc=fc, ec=ec, lw=1.1, ls=ls))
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
    fig, ax = canvas(12, 7, "MunchBox — Conceptual Architecture")
    owner = box(ax, 3, 46, 20, 9, "Restaurant owner", C["user"], "dashboard, reports, settings")
    staff = box(ax, 3, 31, 20, 9, "Kitchen / floor staff", C["user"], "stock updates, sales")
    pos = box(ax, 3, 16, 20, 9, "POS / receipt scanner", C["user"], "pushes sales automatically")

    region(ax, 32, 8, 56, 54, "MunchBox platform", "#fbfcfd")
    caps = [("Inventory\nmanagement", 35, 44), ("Menu &\nrecipes", 53, 44), ("Sales\nrecording", 71, 44),
            ("Demand\nforecasting", 35, 28), ("Reports &\naccuracy", 53, 28), ("Staff &\naccess control", 71, 28)]
    for label, x, y in caps:
        box(ax, x, y, 15, 11, label, C["app"], fs=9.5)
    db = box(ax, 44, 11, 32, 9, "Restaurant data", C["data"], "stock, recipes, sales history, forecasts")
    sched = box(ax, 95, 31, 22, 11, "Scheduled\nforecast runs", C["ops"], fs=9.5)

    arrow(ax, right(owner), (35, 50), "web UI")
    arrow(ax, right(staff), (35, 36), "web UI")
    arrow(ax, right(pos), (44, 17), "sales API")
    arrow(ax, left(sched), (88, 36.5), "daily / N-day")
    ax.text(60, 4, "Goal: restaurants buy the right amount of each ingredient — less waste, fewer stock-outs.",
            ha="center", fontsize=9.5, style="italic", color=MUTED)
    save(fig, "01-conceptual.png")


# ───────────────────────── 2. Logical ─────────────────────────
def logical():
    fig, ax = canvas(12, 8, "MunchBox — Logical Architecture (three tiers)")
    browser = box(ax, 10, 68, 26, 7, "Web browser", C["user"])
    pos = box(ax, 84, 68, 26, 7, "POS / scanner client", C["user"])
    lb = box(ax, 25, 55, 70, 7, "Load balancer — path routing", C["edge"],
             "/*  →  web UI      /api/*  →  API      /intake/*  →  intake", fs=10)

    region(ax, 4, 22, 112, 29, "Application tier (stateless, horizontally scalable)", "#fbfdfb")
    fe = box(ax, 8, 31, 24, 12, "Web UI", C["app"], "Next.js 16 (SSR)")
    api = box(ax, 36, 31, 26, 12, "Core API", C["app"], "FastAPI · JWT · REST")
    fc = box(ax, 36, 24, 26, 5.5, "Bayesian forecaster (PyMC)", "#d7efd9", fs=8)
    intake = box(ax, 66, 31, 22, 12, "Intake API", C["app"], "FastAPI · API key")
    worker = box(ax, 92, 31, 21, 12, "Scheduler worker", C["app"], "APScheduler (1 copy)")

    region(ax, 4, 3, 112, 16, "Data tier", "#fcf9fd")
    db = box(ax, 30, 6, 34, 9, "Relational database", C["data"], "MySQL 8 — 10 tables")
    sec = box(ax, 72, 6, 30, 9, "Secret store", C["data"], "DB password · JWT key · API key")

    arrow(ax, bottom(browser), (35, 62), "HTTP")
    arrow(ax, bottom(pos), (85, 62), "HTTP + X-API-Key")
    arrow(ax, (32, 55), top(fe))
    arrow(ax, (55, 55), top(api))
    arrow(ax, (80, 55), top(intake))
    arrow(ax, right(fe), left(api), "REST", off=(0, 1.6))
    arrow(ax, (49, 31), (49, 29.5))
    arrow(ax, (45, 24), (45, 15), "SQL", both=True, off=(-3.5, 0))
    arrow(ax, (77, 31), (58, 15), "SQL", off=(1, 1))
    arrow(ax, (102, 31), (62, 14), "SQL", off=(6, 2), rad=-0.1)
    arrow(ax, (110, 31), (95, 15), "read at boot", off=(4, 0))
    save(fig, "02-logical.png")


# ───────────────────────── 3. Physical (AWS) ─────────────────────────
def physical():
    fig, ax = canvas(14, 10, "MunchBox — Physical Architecture on AWS (us-east-1)")
    users = box(ax, 55, 89, 30, 6, "Users & POS devices (Internet)", C["user"], fs=10)
    region(ax, 3, 3, 104, 82, "Region us-east-1", "#ffffff", ec=INK, ls="-")
    region(ax, 6, 5, 98, 73, "VPC 10.20.0.0/16", C["vpc"], ec="#1565c0")
    igw = box(ax, 62, 74, 16, 5, "Internet Gateway", C["edge"], fs=8.5)
    alb = box(ax, 14, 64, 82, 6, "Application Load Balancer (spans both AZs) · idle timeout 600 s",
              C["edge"], fs=9.5)

    for i, (x, az) in enumerate([(9, "Availability Zone A"), (57, "Availability Zone B")]):
        region(ax, x, 9, 44, 52, az, C["az"], ec="#90a4ae")
        region(ax, x + 2, 29, 40, 28, f"Public subnet 10.20.{i + 1}.0/24", C["pub"], ec="#66bb6a")
        box(ax, x + 4, 40, 17, 12, "Web EC2", C["app"], "t3.medium\nfrontend·api·intake", fs=9)
        if i == 0:
            box(ax, x + 23, 40, 17, 12, "Worker EC2", "#d7efd9", "scheduler\nASG size 1", fs=9)
        else:
            box(ax, x + 23, 40, 17, 12, "Web EC2", C["app"], "t3.medium\n(scale-out 2→4)", fs=9, ls="--")
        box(ax, x + 4, 31, 36, 6, "app-sg: only from alb-sg", "#ffffff", fs=7.5, bold=False, ec="#66bb6a")
        region(ax, x + 2, 11, 40, 15, f"Data subnet 10.20.1{i + 1}.0/24 (no internet route)", C["priv"],
               ec="#ab47bc")
        box(ax, x + 6, 13, 32, 8, "RDS MySQL " + ("primary" if i == 0 else "standby"), C["data"],
            "db.t3.micro · encrypted · db-sg" if i == 0 else "synchronous replica, auto fail-over", fs=9)
    ax.annotate("", xy=(63, 17), xytext=(47, 17),
                arrowprops=dict(arrowstyle="<|-|>", color="#8e24aa", lw=1.3))
    ax.text(55, 19.5, "Multi-AZ\nreplication", ha="center", fontsize=7, color="#8e24aa")
    region(ax, 11, 57.5, 90, 4, "", "none", ec="none")
    ax.text(55, 7.3, "Web Auto Scaling group — min 2 / max 4, CPU target tracking 50 %, ELB health checks",
            ha="center", fontsize=8.5, color="#2e7d32", fontweight="bold")

    region(ax, 109, 3, 29, 82, "Regional services", "#fafafa", ec=INK, ls="-")
    svcs = [("Amazon ECR", "3 repos, scan on push"), ("Secrets Manager", "db / jwt / intake key"),
            ("CloudWatch", "logs · alarms · metrics"), ("CloudFormation", "whole stack as code"),
            ("Builder EC2", "one-shot image build"), ("Systems Manager", "Session Manager (no SSH)")]
    for k, (n, s) in enumerate(svcs):
        box(ax, 111, 70 - k * 12.5, 25, 9.5, n, C["ops"], s, fs=9)

    arrow(ax, bottom(users), top(igw), "HTTP :80")
    arrow(ax, bottom(igw), (70, 70))
    arrow(ax, (40, 64), (21.5, 52), "/api /intake /", off=(-3, 0))
    arrow(ax, (70, 64), (69.5, 52))
    arrow(ax, (90, 64), (88.5, 52), off=(0, 0))
    arrow(ax, (21, 40), (25, 21), "3306", off=(-4, -5))
    arrow(ax, (40, 40), (33, 21))
    arrow(ax, (69, 40), (35, 21), rad=0.15)
    save(fig, "03-physical-aws.png")


# ───────────────────────── 4. Deployment pipeline ─────────────────────────
def deployment():
    fig, ax = canvas(13, 5.2, "MunchBox — Deployment Flow on AWS Learner Lab")
    y = 22
    steps = [
        ("GitHub", "branch aws-deploy", C["user"]),
        ("CloudFormation", "munchbox-stack.yaml", C["edge"]),
        ("Builder EC2", "git clone → docker build", C["ops"]),
        ("Amazon ECR", "backend · frontend · intake", C["data"]),
        ("Auto Scaling groups", "pull images at boot", C["app"]),
        ("ALB health checks", "in service → AppURL", C["edge"]),
    ]
    bw, gap = 18, 3.4
    boxes = []
    for i, (n, s, c) in enumerate(steps):
        boxes.append(box(ax, 3 + i * (bw + gap), y, bw, 11, n, c, s, fs=9.5))
    for a, b in zip(boxes, boxes[1:]):
        arrow(ax, right(a), left(b))
    notes = ["1. Student / instructor\nuploads template", "2. VPC, ALB, RDS, secrets,\nECR created in parallel",
             "3. Builds 3 images,\npushes, self-terminates", "4. Images tagged\n:latest + git SHA",
             "5. Wait for images, read\nsecrets, run containers", "6. Rolling updates keep\n≥1 instance in service"]
    for i, t in enumerate(notes):
        ax.text(3 + i * (bw + gap) + bw / 2, y - 3, t, ha="center", va="top", fontsize=7.6, color=MUTED)
    ax.text(65, 41, "Secrets Manager → RDS master password, JWT key and intake API key are generated by "
                    "CloudFormation; no secret is stored in Git.", ha="center", fontsize=8.5, style="italic",
            color=MUTED)
    save(fig, "04-deployment.png")


if __name__ == "__main__":
    conceptual()
    logical()
    physical()
    deployment()
    print("diagrams written to", OUT)
