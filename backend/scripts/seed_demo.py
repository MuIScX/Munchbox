"""Seed a demo restaurant so a fresh deployment can be logged into and demonstrated.

Idempotent: does nothing if the demo admin account already exists.

    DEMO_ADMIN_PASSWORD=... python scripts/seed_demo.py

Creates: restaurant "MunchBox Demo Kitchen", admin user (DEMO_ADMIN_EMAIL,
default demo@munchbox.app), one manager staff account, 5 Thai dishes with
recipes, 10 ingredients and ~90 days of sales history (weekday/weekend pattern)
so the Bayesian forecaster has data to learn from.
"""
import os
import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.security import hash_password  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
import app.models  # noqa: E402,F401
from app.models import Ingredient, Menu, Recipe, RestaurantInfo, SaleData, Staff, User  # noqa: E402

EMAIL = os.getenv("DEMO_ADMIN_EMAIL", "demo@munchbox.app")
PASSWORD = os.getenv("DEMO_ADMIN_PASSWORD")
DAYS = int(os.getenv("DEMO_HISTORY_DAYS", "90"))

INGREDIENTS = [  # name, stock, unit, category
    ("Rice", 25000, "g", 1), ("Rice noodles", 8000, "g", 1), ("Chicken", 9000, "g", 2),
    ("Shrimp", 4000, "g", 2), ("Pork", 6000, "g", 2), ("Egg", 180, "unit", 3),
    ("Coconut milk", 10000, "ml", 3), ("Basil", 600, "g", 4), ("Lemongrass", 800, "g", 4),
    ("Mushroom", 3000, "g", 4),
]
MENUS = {  # name: (price, type, base daily sales, {ingredient: amount})
    "Pad Thai": (80, 1, 22, {"Rice noodles": 100, "Shrimp": 60, "Egg": 1}),
    "Green Curry": (90, 1, 16, {"Chicken": 100, "Coconut milk": 200, "Basil": 5}),
    "Tom Yum Goong": (120, 2, 12, {"Shrimp": 80, "Mushroom": 50, "Lemongrass": 10}),
    "Fried Rice": (70, 1, 25, {"Rice": 200, "Pork": 60, "Egg": 1}),
    "Basil Chicken": (75, 1, 20, {"Rice": 180, "Chicken": 90, "Basil": 6, "Egg": 1}),
}


def main():
    if not PASSWORD:
        sys.exit("Set DEMO_ADMIN_PASSWORD")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == EMAIL).first():
            print("demo data already present — nothing to do")
            return

        today = date.today()
        r = RestaurantInfo(name="MunchBox Demo Kitchen", start_date=today - timedelta(days=DAYS),
                           end_date=today + timedelta(days=365), package=2, updated_time=time(9, 0),
                           manager_pin=None, prediction_frequency=1, prediction_days_ahead=7,
                           prediction_run_time=time(2, 0))
        db.add(r)
        db.flush()

        db.add(User(username="demo-owner", email=EMAIL, password=hash_password(PASSWORD),
                    permission=1, restaurant_id=r.id))
        db.add(Staff(name="Demo Manager", username="manager", password=hash_password(PASSWORD),
                     role=1, restaurant_id=r.id))

        ing = {}
        for name, stock, unit, cat in INGREDIENTS:
            i = Ingredient(restaurant_id=r.id, name=name, stock_left=stock, unit=unit,
                           category=cat, last_update=datetime.utcnow())
            db.add(i)
            db.flush()
            ing[name] = i.id

        rng = random.Random(42)
        rows = []
        for name, (price, mtype, base, recipe) in MENUS.items():
            m = Menu(name=name, price=price, type=mtype, restaurant_id=r.id)
            db.add(m)
            db.flush()
            for iname, amount in recipe.items():
                db.add(Recipe(menu_id=m.id, ingredient_id=ing[iname], amount=amount, restaurant_id=r.id))
            for d in range(DAYS, 0, -1):
                day = today - timedelta(days=d)
                factor = 1.5 if day.weekday() >= 4 else 1.0          # Fri–Sun busier
                trend = 1 + (DAYS - d) / DAYS * 0.15                  # slow growth
                qty = max(0, int(rng.gauss(base * factor * trend, base * 0.2)))
                rows.append(SaleData(timestamp=datetime(day.year, day.month, day.day, 12),
                                     amount=qty, menu_id=m.id, restaurant_id=r.id))
        db.add_all(rows)
        db.commit()
        print(f"seeded restaurant {r.id}: {len(MENUS)} menus, {len(INGREDIENTS)} ingredients, "
              f"{len(rows)} sale rows; login {EMAIL}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
