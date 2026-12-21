"""Seed scripts: same data every run, and safe to run again."""

from sqlalchemy import func, select

from app.db.session import WriteSession
from app.models import User
from app.scripts.seed import seed_sample_users
from app.scripts.seed_bulk import bulk_insert, generate_users


def test_generate_users_is_repeatable():
    assert generate_users(100, seed=42) == generate_users(100, seed=42)
    assert generate_users(100, seed=42) != generate_users(100, seed=7)


def test_generate_users_values_are_valid():
    users = generate_users(500, seed=42)
    assert len({u["email"] for u in users}) == 500
    for u in users:
        assert u["age"] is None or 18 <= u["age"] <= 75
        assert len(u["name"]) <= 100 and len(u["email"]) <= 255


def test_bulk_insert_is_safe_to_run_twice(client):
    users = generate_users(50, seed=42)  # same emails as the first 50 of the full bulk seed
    bulk_insert(users, batch_size=20)
    assert bulk_insert(users, batch_size=20) == 0

    emails = [u["email"] for u in users]
    with WriteSession() as session:
        found = session.scalar(select(func.count()).select_from(User).where(User.email.in_(emails)))
    assert found == 50


def test_sample_seed_skips_when_table_has_data(client):
    def count():
        with WriteSession() as session:
            return session.scalar(select(func.count()).select_from(User))

    before = count()
    seed_sample_users()
    assert count() == before
