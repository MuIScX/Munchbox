"""
Prediction scheduler — runs the Bayesian forecast automatically for each
restaurant that has a prediction_frequency set.

Frequency is stored as an integer: number of days between runs.
A value of None (or 0) means manual-only — no scheduled job.
The forecast window is always: tomorrow → (tomorrow + days_ahead - 1 days).

Scaling note
------------
In a horizontally scaled deployment only one instance runs the scheduler
(SCHEDULER_ENABLED=true on the "worker", false on the web tier). Because a
restaurant's schedule can be changed through *any* API instance, the scheduler
re-syncs from the database every SCHEDULER_SYNC_MINUTES and only replaces a job
when its configuration actually changed (so the next run time is preserved).
"""

import logging
from datetime import datetime, time as dt_time, timedelta

import pytz
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.db import SessionLocal
from app.forecasting import run_forecast_job
from app.models.ingredient import Ingredient
from app.models.restaurant import RestaurantInfo

logger = logging.getLogger(__name__)

bkk = pytz.timezone("Asia/Bangkok")
scheduler = BackgroundScheduler(timezone=bkk)

SYNC_JOB_ID = "sync_restaurant_schedules"
# restaurant_id -> (frequency_days, days_ahead, run_time) currently scheduled
_scheduled_config: dict[int, tuple] = {}


def _run_predictions_for_restaurant(restaurant_id: int, days_ahead: int):
    """Called by APScheduler. Runs the forecast for every active ingredient."""
    logger.info("[scheduler] Running predictions for restaurant %s (%s days ahead)", restaurant_id, days_ahead)
    db = SessionLocal()
    try:
        today = datetime.now(bkk).date()
        tomorrow = (today + timedelta(days=1)).strftime("%Y-%m-%d")
        end_date = (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

        ingredients = db.query(Ingredient).filter(
            Ingredient.restaurant_id == restaurant_id,
            Ingredient.is_active == 1,
        ).all()

        for ingredient in ingredients:
            try:
                payload = run_forecast_job(
                    restaurant_id=restaurant_id,
                    sell_price=150.0,
                    buy_price=100.0,
                    start_date=tomorrow,
                    end_date=end_date,
                    strategy="2",
                    ingredient_name=ingredient.name,
                    ingredient_id=ingredient.id,
                    save_to_db=True,
                    return_chart=True,
                )
                if "error" in payload:
                    logger.warning("[scheduler] %s: %s", ingredient.name, payload["error"])
                else:
                    logger.info("[scheduler] %s: OK", ingredient.name)
            except Exception:
                logger.exception("[scheduler] %s failed", ingredient.name)
    finally:
        db.close()


def _job_id(restaurant_id: int) -> str:
    return f"predict_restaurant_{restaurant_id}"


def _first_run(run_time: dt_time, frequency_days: int) -> datetime:
    """First run: today + frequency_days at run_time (Bangkok time)."""
    target = datetime.now(bkk).date() + timedelta(days=frequency_days)
    return bkk.localize(datetime(target.year, target.month, target.day, run_time.hour, run_time.minute))


def schedule_restaurant(restaurant_id: int, frequency_days: int | None, days_ahead: int = 7,
                        run_time: dt_time = dt_time(0, 0)):
    """Add, replace or remove the scheduled job for one restaurant."""
    job_id = _job_id(restaurant_id)
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
    _scheduled_config.pop(restaurant_id, None)

    if not frequency_days or frequency_days <= 0:
        logger.info("[scheduler] Restaurant %s: auto-prediction disabled", restaurant_id)
        return

    start = _first_run(run_time, frequency_days)
    scheduler.add_job(
        _run_predictions_for_restaurant,
        trigger=IntervalTrigger(days=frequency_days, start_date=start, timezone=bkk),
        id=job_id,
        args=[restaurant_id, days_ahead],
        replace_existing=True,
        misfire_grace_time=3600,
        coalesce=True,
        max_instances=1,
    )
    _scheduled_config[restaurant_id] = (frequency_days, days_ahead, run_time)
    logger.info("[scheduler] Restaurant %s: every %s day(s) at %s BKK, %s days ahead, first run %s",
                restaurant_id, frequency_days, run_time.strftime("%H:%M"), days_ahead, start)


def sync_schedules():
    """Reconcile scheduled jobs with the restaurant settings stored in the DB."""
    db = SessionLocal()
    try:
        seen = set()
        for r in db.query(RestaurantInfo).all():
            freq = r.prediction_frequency if r.prediction_frequency and r.prediction_frequency > 0 else None
            config = (freq, r.prediction_days_ahead or 7, r.prediction_run_time or dt_time(0, 0))
            seen.add(r.id)
            current = _scheduled_config.get(r.id)
            if freq is None:
                if current is not None:
                    schedule_restaurant(r.id, None)
            elif current != config:
                schedule_restaurant(r.id, *config)
        for stale in set(_scheduled_config) - seen:
            schedule_restaurant(stale, None)
    except Exception:
        logger.exception("[scheduler] schedule sync failed")
    finally:
        db.close()


def start():
    if scheduler.running:
        return
    scheduler.start()
    sync_schedules()
    scheduler.add_job(
        sync_schedules,
        trigger=IntervalTrigger(minutes=settings.SCHEDULER_SYNC_MINUTES),
        id=SYNC_JOB_ID,
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    logger.info("[scheduler] APScheduler started")


def is_running() -> bool:
    return scheduler.running


def get_next_run(restaurant_id: int) -> str | None:
    """Next scheduled run as ISO string, or None if not scheduled on this instance."""
    if not scheduler.running:
        return None
    job = scheduler.get_job(_job_id(restaurant_id))
    if job and job.next_run_time:
        return job.next_run_time.isoformat()
    return None


def stop():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("[scheduler] APScheduler stopped")
