"""Write to the append only audit table."""

from typing import Any

from sqlalchemy.orm import Session

from nairavoice.models import AuditEvent


def record(
    session: Session, *, actor: str, action: str, user_id: str | None, **detail: Any
) -> None:
    session.add(AuditEvent(actor=actor, action=action, user_id=user_id, detail=detail))
