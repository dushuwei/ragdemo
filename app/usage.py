from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db import SessionLocal, configure_session
from app.models import ModelUsage


@dataclass
class UsageRecord:
    provider: str
    model: str
    status: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int | None
    error_message: str | None
    created_at: datetime | None = None


class DbUsageStore:
    def __init__(self, session_factory: sessionmaker = SessionLocal):
        self.session_factory = session_factory

    def record(self, record: UsageRecord) -> None:
        with self.session_factory() as session:
            session.add(
                ModelUsage(
                    created_at=record.created_at,
                    provider=record.provider,
                    model=record.model,
                    status=record.status,
                    prompt_tokens=record.prompt_tokens,
                    completion_tokens=record.completion_tokens,
                    total_tokens=record.total_tokens,
                    latency_ms=record.latency_ms,
                    error_message=record.error_message,
                )
            )
            session.commit()

    def summary(self, days: int = 7) -> dict:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        with self.session_factory() as session:
            rows = session.scalars(
                select(ModelUsage).where(ModelUsage.created_at >= since).order_by(ModelUsage.created_at.desc())
            ).all()
            totals = {
                "requests": len(rows),
                "success_requests": sum(1 for row in rows if row.status == "success"),
                "failed_requests": sum(1 for row in rows if row.status != "success"),
                "prompt_tokens": sum(row.prompt_tokens or 0 for row in rows),
                "completion_tokens": sum(row.completion_tokens or 0 for row in rows),
                "total_tokens": sum(row.total_tokens or 0 for row in rows),
                "avg_latency_ms": round(
                    sum(row.latency_ms or 0 for row in rows) / max(sum(1 for row in rows if row.latency_ms is not None), 1),
                    2,
                ),
            }
            by_model_map: dict[str, dict] = {}
            daily_map: dict[date, dict] = {}
            recent_failures = []
            for row in rows:
                model_bucket = by_model_map.setdefault(
                    row.model,
                    {
                        "model": row.model,
                        "provider": row.provider,
                        "requests": 0,
                        "success_requests": 0,
                        "failed_requests": 0,
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "total_tokens": 0,
                        "avg_latency_ms": 0,
                    },
                )
                model_bucket["requests"] += 1
                model_bucket["success_requests"] += 1 if row.status == "success" else 0
                model_bucket["failed_requests"] += 1 if row.status != "success" else 0
                model_bucket["prompt_tokens"] += row.prompt_tokens or 0
                model_bucket["completion_tokens"] += row.completion_tokens or 0
                model_bucket["total_tokens"] += row.total_tokens or 0
                if row.latency_ms is not None:
                    model_bucket["avg_latency_ms"] += row.latency_ms
                if row.status != "success" and len(recent_failures) < 10:
                    recent_failures.append(
                        {
                            "created_at": row.created_at.isoformat() if row.created_at else None,
                            "provider": row.provider,
                            "model": row.model,
                            "status": row.status,
                            "error_message": row.error_message,
                        }
                    )

                day_key = (row.created_at or datetime.now(timezone.utc)).date()
                day_bucket = daily_map.setdefault(
                    day_key,
                    {
                        "date": day_key.isoformat(),
                        "requests": 0,
                        "success_requests": 0,
                        "failed_requests": 0,
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "total_tokens": 0,
                    },
                )
                day_bucket["requests"] += 1
                day_bucket["success_requests"] += 1 if row.status == "success" else 0
                day_bucket["failed_requests"] += 1 if row.status != "success" else 0
                day_bucket["prompt_tokens"] += row.prompt_tokens or 0
                day_bucket["completion_tokens"] += row.completion_tokens or 0
                day_bucket["total_tokens"] += row.total_tokens or 0

            by_model = []
            for model_bucket in by_model_map.values():
                model_bucket["avg_latency_ms"] = round(
                    model_bucket["avg_latency_ms"] / max(model_bucket["requests"], 1), 2
                )
                by_model.append(model_bucket)
            by_model.sort(key=lambda item: item["requests"], reverse=True)

            daily = [daily_map[key] for key in sorted(daily_map.keys())]
            return {
                "totals": totals,
                "by_model": by_model,
                "daily": daily,
                "recent_failures": recent_failures,
            }


class NoopUsageStore:
    def record(self, record: UsageRecord) -> None:
        del record

    def summary(self, days: int = 7) -> dict:
        del days
        return {
            "totals": {
                "requests": 0,
                "success_requests": 0,
                "failed_requests": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "avg_latency_ms": 0,
            },
            "by_model": [],
            "daily": [],
            "recent_failures": [],
        }
