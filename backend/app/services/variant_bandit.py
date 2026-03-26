"""Thompson-style prioritization for draft queues (uses parent stats for scale clones)."""

from __future__ import annotations

import random
import uuid

from sqlalchemy.orm import Session

from app.models.revenue_loop import ContentItem


def thompson_sample_priority(session: Session, item: ContentItem) -> float:
    """
    Higher is better. Drafts with a clone_of parent borrow that parent's click/conversion counts.
    """
    meta = item.machine_meta or {}
    raw = meta.get("clone_of")
    src = item
    if raw:
        try:
            pid = uuid.UUID(str(raw))
            parent = session.get(ContentItem, pid)
            if parent is not None:
                src = parent
        except (ValueError, TypeError):
            pass
    succ = max(0, int(src.attributed_conversions))
    clicks = max(0, int(src.attributed_clicks))
    fail = max(0, clicks - succ)
    return random.betavariate(1.0 + float(succ), 1.0 + float(fail))
