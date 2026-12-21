"""Bulk insert generated test users on the primary.

Usage (from the backend/ folder):
    uv run python -m app.scripts.seed_bulk                 # 20000 users
    uv run python -m app.scripts.seed_bulk --count 50000

Safe to run again: emails are fixed per number, and existing ones are skipped.
"""

import argparse
import logging
import random
import time

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.init_db import create_tables, wait_for_primary
from app.db.session import write_engine
from app.models import User

log = logging.getLogger("seed_bulk")

# Random names and cities are picked from these lists.
FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Krishna", "Ishaan", "Rohan",
    "Kabir", "Ayaan", "Rahul", "Karan", "Nikhil", "Siddharth", "Manish", "Vikram", "Amit", "Rajesh",
    "Ananya", "Diya", "Priya", "Isha", "Kavya", "Meera", "Sneha", "Pooja", "Neha", "Tanvi",
    "Aditi", "Riya", "Shreya", "Nisha", "Divya", "Anjali", "Sakshi", "Kriti", "Simran", "Aisha",
]

LAST_NAMES = [
    "Sharma", "Patel", "Gupta", "Singh", "Rao", "Iyer", "Mehta", "Nair", "Verma", "Kapoor",
    "Joshi", "Reddy", "Malhotra", "Desai", "Bose", "Kulkarni", "Yadav", "Menon", "Jain", "Shah",
    "Chopra", "Das", "Mishra", "Pandey", "Agarwal", "Saxena", "Pillai", "Chauhan", "Thakur", "Banerjee",
]

CITIES = [
    "Delhi", "Mumbai", "Bengaluru", "Hyderabad", "Chennai", "Kolkata", "Pune", "Ahmedabad",
    "Jaipur", "Lucknow", "Kochi", "Chandigarh", "Indore", "Bhopal", "Nagpur", "Surat",
    "Goa", "Patna", "Bhubaneswar", "Guwahati",
]


def generate_users(count: int, seed: int) -> list[dict]:
    """Build `count` fake users. Each email ends with a unique number."""
    rng = random.Random(seed)  # fixed seed, so the same data every run
    users = []
    for n in range(1, count + 1):
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        users.append(
            {
                "name": f"{first} {last}",
                "email": f"{first.lower()}.{last.lower()}.{n:06d}@test.example.com",
                "age": rng.randint(18, 75) if rng.random() > 0.05 else None,
                "city": rng.choice(CITIES) if rng.random() > 0.03 else None,
                "is_active": rng.random() > 0.2,
            }
        )
    return users


def bulk_insert(users: list[dict], batch_size: int) -> int:
    """Insert in batches, one transaction. Returns how many rows were new."""
    stmt = insert(User).on_conflict_do_nothing(index_elements=["email"])
    count_stmt = select(func.count()).select_from(User)
    with write_engine.begin() as conn:
        # Batch rowcount is not reliable, so compare the table size instead.
        before = conn.execute(count_stmt).scalar_one()
        for start in range(0, len(users), batch_size):
            conn.execute(stmt, users[start : start + batch_size])
            log.info("Batch %d-%d done", start + 1, min(start + batch_size, len(users)))
        after = conn.execute(count_stmt).scalar_one()
    return after - before


def main() -> None:
    """Read CLI options, then generate and insert the users."""
    parser = argparse.ArgumentParser(description="Bulk insert test users")
    parser.add_argument("--count", type=int, default=20000)
    parser.add_argument("--batch-size", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    wait_for_primary()
    create_tables()

    started = time.monotonic()
    users = generate_users(args.count, args.seed)
    inserted = bulk_insert(users, args.batch_size)
    log.info(
        "Inserted %d new users (%d skipped as existing) in %.1fs",
        inserted, args.count - inserted, time.monotonic() - started,
    )


if __name__ == "__main__":
    main()
