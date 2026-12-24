from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import AIReservation, AIUsageEvent, SystemSetting

DEFAULT_ACCESS_POLICY = {
    "registration_mode": "manual_approval",
    "public_registration": True,
}
DEFAULT_AI_LIMITS = {
    "daily_operations": 5,
    "per_user_concurrent": 1,
    "application_concurrent": 3,
}


def get_setting(db: Session, key: str, default: dict[str, Any]) -> dict[str, Any]:
    setting = db.get(SystemSetting, key)
    if setting is None:
        return dict(default)
    return dict(default) | dict(setting.value_json)


def set_setting(db: Session, key: str, value: dict[str, Any]) -> dict[str, Any]:
    setting = db.get(SystemSetting, key)
    if setting is None:
        setting = SystemSetting(key=key, value_json=value)
        db.add(setting)
    else:
        setting.value_json = value
    db.commit()
    db.refresh(setting)
    return dict(setting.value_json)


def remaining_allowance(db: Session, user_id: str) -> int:
    limits = get_setting(db, "ai_limits", DEFAULT_AI_LIMITS)
    limit = max(0, int(limits["daily_operations"]))
    start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    used = len(
        db.scalars(
            select(AIUsageEvent).where(
                AIUsageEvent.user_id == user_id,
                AIUsageEvent.status == "completed",
                AIUsageEvent.created_at >= start,
            )
        ).all()
    )
    return max(0, limit - used)


def reserve_ai_operation(
    db: Session,
    *,
    user_id: str,
    operation_type: str,
    correlation_id: str | None,
) -> tuple[AIReservation | None, str | None]:
    limits = get_setting(db, "ai_limits", DEFAULT_AI_LIMITS)
    now = datetime.now(UTC)

    lock_setting = db.get(SystemSetting, "ai_usage_lock")
    if lock_setting is not None:
        locked = bool(lock_setting.value_json.get("locked", False))
        if locked:
            return None, "AI operations are temporarily disabled."

    lock_setting = db.get(SystemSetting, "ai_usage_lock")
    if lock_setting is None:
        lock_setting = SystemSetting(
            key="ai_usage_lock",
            value_json={"locked": True},
        )
        db.add(lock_setting)
        db.commit()
    db.scalar(
        select(SystemSetting)
        .where(SystemSetting.key == "ai_usage_lock")
        .with_for_update()
    )

    expired = db.scalars(
        select(AIReservation).where(
            AIReservation.status == "active",
            AIReservation.expires_at < now,
        )
    ).all()
    for reservation in expired:
        reservation.status = "expired"

    if remaining_allowance(db, user_id) <= 0:
        db.commit()
        return None, "Daily AI operation allowance reached."

    per_user = int(limits["per_user_concurrent"])
    active_for_user = len(
        db.scalars(
            select(AIReservation).where(
                AIReservation.user_id == user_id,
                AIReservation.status == "active",
            )
        ).all()
    )
    if active_for_user >= per_user:
        db.commit()
        return None, "Another AI operation is already active."

    app_limit = int(limits["application_concurrent"])
    active_app = len(
        db.scalars(select(AIReservation).where(AIReservation.status == "active")).all()
    )
    if active_app >= app_limit:
        db.commit()
        return None, "Application AI capacity is currently reached."

    reservation = AIReservation(
        user_id=user_id,
        operation_type=operation_type,
        status="active",
        correlation_id=correlation_id,
        expires_at=now + timedelta(minutes=15),
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation, None


def complete_ai_reservation(
    db: Session,
    *,
    reservation: AIReservation,
    status: str,
) -> None:
    reservation.status = status
    db.add(
        AIUsageEvent(
            user_id=reservation.user_id,
            operation_type=reservation.operation_type,
            status="completed" if status == "completed" else "failed",
            correlation_id=reservation.correlation_id,
        )
    )
    db.commit()
