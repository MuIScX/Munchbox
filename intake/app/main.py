"""Munchbox Intake API — external endpoint for POS / scanner devices to push sales."""
from fastapi import FastAPI

from app.api.sales import router

app = FastAPI(title="Munchbox Intake API", version="2.1.0")

# Behind an AWS Application Load Balancer the path is forwarded unchanged
# (/intake/receive), while the Linode nginx strips the prefix (/receive).
# Mounting the router twice keeps both deployments working.
app.include_router(router, prefix="/intake")
app.include_router(router, include_in_schema=False)
