import json
from pathlib import Path
from sqlalchemy.orm import Session
from app.config import settings
from app.db import SessionLocal, Base, engine
from app.models import Restaurant, Dish


def seed_database(db: Session, data_dir: Path | None = None) -> dict:
    """Idempotently seed restaurants and dishes from JSON files, preserving all IDs."""
    d_dir = data_dir or Path(settings.DATA_DIR)
    restaurants_path = d_dir / "restaurants.json"
    dishes_path = d_dir / "dishes.json"

    restaurants_data = json.loads(restaurants_path.read_text(encoding="utf-8"))
    dishes_data = json.loads(dishes_path.read_text(encoding="utf-8"))

    existing_r = {r.id for r in db.query(Restaurant.id).all()}
    r_added = 0
    for item in restaurants_data:
        if item["id"] not in existing_r:
            db.add(
                Restaurant(
                    id=item["id"],
                    name=item["name"],
                    city=item["city"],
                    cuisine=item["cuisine"],
                    description=item.get("description", ""),
                    lat=float(item["lat"]),
                    lng=float(item["lng"]),
                    rating=float(item["rating"]),
                    open_hours=item["open_hours"],
                    is_open=bool(item["is_open"]),
                    price_band=int(item["price_band"]),
                )
            )
            r_added += 1
    db.commit()

    existing_d = {d.id for d in db.query(Dish.id).all()}
    d_added = 0
    for item in dishes_data:
        if item["id"] not in existing_d:
            spice = int(item.get("spice_level", 1))
            if spice < 0 or spice > 5:
                raise ValueError(f"Invalid spice_level {spice} for dish {item['id']}")
            db.add(
                Dish(
                    id=item["id"],
                    restaurant_id=item["restaurant_id"],
                    name=item["name"],
                    veg_type=item["veg_type"],
                    jain_friendly=bool(item["jain_friendly"]),
                    spice_level=spice,
                    allergens=list(item.get("allergens", [])),
                    price=int(item["price"]),
                    prep_minutes=int(item["prep_minutes"]),
                    rating=float(item["rating"]),
                )
            )
            d_added += 1
    db.commit()
    return {
        "restaurants_added": r_added,
        "dishes_added": d_added,
        "restaurants_total": db.query(Restaurant).count(),
        "dishes_total": db.query(Dish).count(),
    }


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        stats = seed_database(db)
        print(f"Seed complete: {stats}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
