"""Classe base declarativa do SQLAlchemy 2.0."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base para todos os modelos ORM."""

    def __repr__(self) -> str:  # pragma: no cover - utilitario de debug
        pk = getattr(self, "id", None)
        return f"<{self.__class__.__name__} id={pk}>"
