"""Seed 20 sample users if the users table is empty.

Runs automatically when the backend starts. Can also be run by hand
from the backend/ folder:
    uv run python -m app.scripts.seed
"""

import logging

from sqlalchemy import func, select

from app.db.init_db import create_tables, wait_for_primary
from app.db.session import WriteSession
from app.models import User

log = logging.getLogger(__name__)

# (name, email, age, city). Every 5th user is created inactive.
SAMPLE_USERS = [
    ("Aarav Sharma", "aarav.sharma@example.com", 28, "Delhi"),
    ("Priya Patel", "priya.patel@example.com", 34, "Mumbai"),
    ("Rohan Gupta", "rohan.gupta@example.com", 22, "Bengaluru"),
    ("Ananya Singh", "ananya.singh@example.com", 30, "Delhi"),
    ("Vikram Rao", "vikram.rao@example.com", 41, "Hyderabad"),
    ("Sneha Iyer", "sneha.iyer@example.com", 26, "Chennai"),
    ("Arjun Mehta", "arjun.mehta@example.com", 37, "Mumbai"),
    ("Kavya Nair", "kavya.nair@example.com", 24, "Kochi"),
    ("Rahul Verma", "rahul.verma@example.com", 45, "Pune"),
    ("Isha Kapoor", "isha.kapoor@example.com", 29, "Delhi"),
    ("Aditya Joshi", "aditya.joshi@example.com", 33, "Pune"),
    ("Meera Reddy", "meera.reddy@example.com", 27, "Hyderabad"),
    ("Karan Malhotra", "karan.malhotra@example.com", 39, "Chandigarh"),
    ("Pooja Desai", "pooja.desai@example.com", 31, "Ahmedabad"),
    ("Siddharth Bose", "siddharth.bose@example.com", 36, "Kolkata"),
    ("Neha Kulkarni", "neha.kulkarni@example.com", 23, "Bengaluru"),
    ("Manish Yadav", "manish.yadav@example.com", 48, "Lucknow"),
    ("Divya Menon", "divya.menon@example.com", 35, "Chennai"),
    ("Nikhil Jain", "nikhil.jain@example.com", 26, "Jaipur"),
    ("Tanvi Shah", "tanvi.shah@example.com", 32, "Mumbai"),
]


def seed_sample_users() -> None:
    """Insert SAMPLE_USERS on the primary, only if the table is empty."""
    with WriteSession() as session:
        if session.scalar(select(func.count()).select_from(User)):
            log.info("users table is not empty, skipping sample data")
            return
        for i, (name, email, age, city) in enumerate(SAMPLE_USERS):
            session.add(User(name=name, email=email, age=age, city=city, is_active=i % 5 != 4))
        session.commit()
        log.info("Seeded %d users", len(SAMPLE_USERS))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    wait_for_primary()
    create_tables()
    seed_sample_users()
