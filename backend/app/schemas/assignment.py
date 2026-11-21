"""Odev (Assignment) API semalari."""
from pydantic import BaseModel, ConfigDict


class AssignmentOut(BaseModel):
    """Listelemede donen odev ozeti."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    baslik: str
    aciklama: str | None = None
