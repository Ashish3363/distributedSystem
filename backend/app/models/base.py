"""Declarative base shared by all models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Parent class for every table. Holds the metadata used by create_tables()."""
