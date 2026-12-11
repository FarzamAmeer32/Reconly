"""Shared SQLAlchemy base used by database models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class that registers ORM models for migrations."""
