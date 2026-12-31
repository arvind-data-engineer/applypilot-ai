"""SQLAlchemy declarative base.

Future models must inherit from ``Base``. Alembic uses ``Base.metadata`` for
autogenerate, so importing new models in ``app.models`` is enough to register
them without changing the database layer.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""

    pass
