"""Seed the database from the canonical starter-pack files in data/.

Idempotent: rows are matched by their stable primary keys and updated only
when stored values differ. Safe to run repeatedly. Does not delete records.

Run from the repository root:

    PYTHONPATH=backend .venv\\Scripts\\python -m app.database.seed
"""

import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.database.session import get_session_factory
from app.models import (
    Customer,
    KnowledgeDocument,
    Order,
    Ticket,
)

DATA_DIR = PROJECT_ROOT / "data"
KB_DIR = DATA_DIR / "knowledge_base"


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Seed input missing: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Seed input is not valid JSON: {path} ({exc})") from exc


def _parse_dt(value) -> datetime | None:
    """Parse an ISO timestamp/date into a naive UTC datetime."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value))
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _parse_date(value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def _norm(value):
    """Normalize a value for change detection (datetimes -> naive UTC)."""
    if isinstance(value, datetime):
        return _parse_dt(value)
    return value


def _upsert(session: Session, model, pk_value, values: dict, counts: dict) -> None:
    """Insert or update one row matched by primary key.

    counts keys: inserted, updated, skipped.
    """
    existing = session.get(model, pk_value)
    if existing is None:
        session.add(model(**values))
        counts["inserted"] += 1
        return
    changed = False
    for key, new_value in values.items():
        if key == model.__mapper__.primary_key[0].name:
            continue
        old_value = getattr(existing, key)
        if _norm(old_value) != _norm(new_value):
            setattr(existing, key, new_value)
            changed = True
    counts["updated" if changed else "skipped"] += 1


def _kb_field(text: str, name: str) -> str | None:
    match = re.search(rf"^{name}:\s*(.+)$", text, flags=re.MULTILINE | re.IGNORECASE)
    return match.group(1).strip() if match else None


def _kb_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def seed_customers(session: Session, counts: dict) -> None:
    for row in _load_json(DATA_DIR / "customers.json"):
        _upsert(
            session,
            Customer,
            row["customer_id"],
            {
                "customer_id": row["customer_id"],
                "name": row["name"],
                "email": row["email"],
                "tier": row.get("tier"),
                "country": row.get("country"),
                "created_at": _parse_dt(row.get("created_at")) or _parse_dt("1970-01-01"),
                "verified": bool(row.get("verified", False)),
                "tags": row.get("tags") or [],
            },
            counts,
        )


def seed_orders(session: Session, counts: dict) -> None:
    for row in _load_json(DATA_DIR / "orders.json"):
        _upsert(
            session,
            Order,
            row["order_id"],
            {
                "order_id": row["order_id"],
                "customer_id": row["customer_id"],
                "status": row["status"],
                "placed_at": _parse_date(row.get("placed_at")),
                "delivered_at": _parse_date(row.get("delivered_at")),
                "eligible_return_until": _parse_date(row.get("eligible_return_until")),
                "total": row.get("total"),
                "currency": row.get("currency"),
                "payment_status": row.get("payment_status"),
                "tracking_number": row.get("tracking_number"),
                "items": row.get("items") or [],
            },
            counts,
        )


def seed_tickets(session: Session, counts: dict) -> None:
    for row in _load_json(DATA_DIR / "tickets.json"):
        _upsert(
            session,
            Ticket,
            row["ticket_id"],
            {
                "ticket_id": row["ticket_id"],
                "customer_id": row["customer_id"],
                "order_id": row.get("order_id"),
                "channel": row.get("channel"),
                "subject": row["subject"],
                "body": row["body"],
                "status": row.get("status", "open"),
                # category/priority/sentiment/should_escalate are triage outputs,
                # not seed data; expected_* labels are eval-only and ignored.
                "created_at": _parse_dt(row.get("created_at")) or _parse_dt("1970-01-01"),
            },
            counts,
        )


def seed_knowledge_documents(session: Session, counts: dict) -> None:
    for path in sorted(KB_DIR.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        doc_id = _kb_field(content, "Doc ID")
        if not doc_id:
            raise SystemExit(f"Knowledge document is missing 'Doc ID:': {path}")
        _upsert(
            session,
            KnowledgeDocument,
            doc_id,
            {
                "doc_id": doc_id,
                "title": _kb_title(content, path.stem),
                "source_path": str(path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "content": content,
                "version": _kb_field(content, "Version"),
                "audience": _kb_field(content, "Audience"),
                "metadata_": {},
                "checksum": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            },
            counts,
        )


def run_seed(session: Session) -> dict[str, dict[str, int]]:
    """Seed all entities in one transaction. Returns per-entity counters."""
    results = {
        "customers": {"inserted": 0, "updated": 0, "skipped": 0},
        "orders": {"inserted": 0, "updated": 0, "skipped": 0},
        "tickets": {"inserted": 0, "updated": 0, "skipped": 0},
        "knowledge_documents": {"inserted": 0, "updated": 0, "skipped": 0},
    }
    seed_customers(session, results["customers"])
    seed_orders(session, results["orders"])
    seed_tickets(session, results["tickets"])
    seed_knowledge_documents(session, results["knowledge_documents"])
    return results


def _print_summary(results: dict[str, dict[str, int]]) -> None:
    for entity, counts in results.items():
        print(
            f"{entity}: {counts['inserted']} inserted, "
            f"{counts['updated']} updated, {counts['skipped']} skipped"
        )


def main() -> None:
    session = get_session_factory()()
    try:
        results = run_seed(session)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    _print_summary(results)
    print("Seed complete.")


if __name__ == "__main__":
    main()
