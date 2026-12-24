from app.models import Restaurant, Dish
from app.seed import seed_database


def test_seed_counts_and_ids(db_session):
    assert db_session.query(Restaurant).count() == 120
    assert db_session.query(Dish).count() == 3000

    r001 = db_session.query(Restaurant).filter_by(id="R001").first()
    assert r001 is not None
    d0001 = db_session.query(Dish).filter_by(id="D0001").first()
    assert d0001 is not None
    assert d0001.restaurant_id == "R001"

    # spice_level 0 must be accepted
    spice0 = db_session.query(Dish).filter(Dish.spice_level == 0).count()
    assert spice0 > 0

    # closed restaurants preserved
    closed = db_session.query(Restaurant).filter(Restaurant.is_open == False).count()  # noqa: E712
    assert closed == 9


def test_seed_is_repeatable(db_session):
    stats = seed_database(db_session)
    assert stats["restaurants_added"] == 0
    assert stats["dishes_added"] == 0
    assert stats["restaurants_total"] == 120
    assert stats["dishes_total"] == 3000
