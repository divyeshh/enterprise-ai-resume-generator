from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserRole
from app.schemas.auth import RegisterRequest

VALID_PASSWORD = "SecurePass123!"


def test_password_hashing_and_verification() -> None:
    password_hash = hash_password(VALID_PASSWORD)

    assert password_hash != VALID_PASSWORD
    assert verify_password(VALID_PASSWORD, password_hash)
    assert not verify_password("WrongPass123!", password_hash)


def test_database_initialization(db_session) -> None:
    session, _ = db_session
    user = User(
        full_name="Synthetic User",
        email_normalized="synthetic@example.com",
        password_hash=hash_password(VALID_PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=False,
    )
    session.add(user)
    session.commit()

    saved = session.scalar(
        select(User).where(User.email_normalized == "synthetic@example.com")
    )
    assert saved is not None
    assert saved.role == UserRole.USER
    assert saved.is_approved is False


def test_registration(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Synthetic User",
            "email": "Person@Example.com",
            "password": VALID_PASSWORD,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "person@example.com"
    assert body["role"] == "user"
    assert body["is_approved"] is False
    assert "password_hash" not in body


def test_duplicate_registration(client) -> None:
    payload = {
        "full_name": "Synthetic User",
        "email": "duplicate@example.com",
        "password": VALID_PASSWORD,
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    response = client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 409


def test_invalid_registration_input(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "", "email": "not-an-email", "password": "weak"},
    )
    assert response.status_code == 422


def test_privilege_escalation_payload_is_ignored(client) -> None:
    payload = RegisterRequest(
        full_name="Synthetic Admin",
        email="admin-test@example.com",
        password=VALID_PASSWORD,
    )
    response = client.post(
        "/api/v1/auth/register",
        json=payload.model_dump() | {"role": "admin", "is_approved": True},
    )

    assert response.status_code == 201
    assert response.json()["role"] == "user"
    assert response.json()["is_approved"] is False


def test_unapproved_login_rejected(client) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Synthetic User",
            "email": "unapproved@example.com",
            "password": VALID_PASSWORD,
        },
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "unapproved@example.com", "password": VALID_PASSWORD},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid email or password"


def test_successful_approved_login_and_me(client, db_session) -> None:
    session, _ = db_session
    user = User(
        full_name="Approved User",
        email_normalized="approved@example.com",
        password_hash=hash_password(VALID_PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add(user)
    session.commit()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "approved@example.com", "password": VALID_PASSWORD},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "approved@example.com"


def test_invalid_password(client, db_session) -> None:
    session, _ = db_session
    session.add(
        User(
            full_name="Approved User",
            email_normalized="password@example.com",
            password_hash=hash_password(VALID_PASSWORD),
            role=UserRole.USER,
            is_active=True,
            is_approved=True,
        )
    )
    session.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "password@example.com", "password": "WrongPass123!"},
    )
    assert response.status_code == 401


def test_protected_endpoint_requires_token(client) -> None:
    response = client.get("/api/v1/auth/protected")
    assert response.status_code == 401


def test_inactive_user_rejected(client, db_session) -> None:
    session, _ = db_session
    session.add(
        User(
            full_name="Inactive User",
            email_normalized="inactive@example.com",
            password_hash=hash_password(VALID_PASSWORD),
            role=UserRole.USER,
            is_active=False,
            is_approved=True,
        )
    )
    session.commit()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@example.com", "password": VALID_PASSWORD},
    )
    assert login.status_code == 403


def test_malformed_and_expired_tokens(client) -> None:
    malformed = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert malformed.status_code == 401

    settings = get_settings()
    expired_payload = {
        "sub": "missing-user",
        "role": "user",
        "iat": datetime.now(UTC) - timedelta(minutes=2),
        "exp": datetime.now(UTC) - timedelta(minutes=1),
    }
    expired = jwt.encode(
        expired_payload,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert response.status_code == 401


def test_create_and_decode_access_token(db_session) -> None:
    session, _ = db_session
    user = User(
        full_name="Token User",
        email_normalized="token@example.com",
        password_hash=hash_password(VALID_PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add(user)
    session.commit()

    token = create_access_token(user.id, user.role.value)
    payload = decode_access_token(token)
    assert payload["sub"] == user.id
    assert payload["role"] == "user"


def test_admin_authorization_and_approval_workflow(client, db_session) -> None:
    session, _ = db_session
    admin = User(
        full_name="Admin",
        email_normalized="admin@example.com",
        password_hash=hash_password(VALID_PASSWORD),
        role=UserRole.ADMIN,
        is_active=True,
        is_approved=True,
    )
    regular = User(
        full_name="Regular",
        email_normalized="regular@example.com",
        password_hash=hash_password(VALID_PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=False,
    )
    session.add_all([admin, regular])
    session.commit()

    regular_login = client.post(
        "/api/v1/auth/login",
        json={"email": "regular@example.com", "password": VALID_PASSWORD},
    )
    assert regular_login.status_code == 403

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": VALID_PASSWORD},
    )
    admin_token = admin_login.json()["access_token"]

    users = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert users.status_code == 200

    approval = client.patch(
        f"/api/v1/admin/users/{regular.id}/approval",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_approved": True},
    )
    assert approval.status_code == 200
    assert approval.json()["is_approved"] is True

    regular_login = client.post(
        "/api/v1/auth/login",
        json={"email": "regular@example.com", "password": VALID_PASSWORD},
    )
    assert regular_login.status_code == 200


def test_regular_user_cannot_use_admin_endpoints(client, db_session) -> None:
    session, _ = db_session
    regular = User(
        full_name="Regular",
        email_normalized="regular-admin-test@example.com",
        password_hash=hash_password(VALID_PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add(regular)
    session.commit()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "regular-admin-test@example.com", "password": VALID_PASSWORD},
    )
    token = login.json()["access_token"]
    response = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_authentication_rate_limit(client) -> None:
    for _ in range(get_settings().rate_limit_per_minute):
        client.post(
            "/api/v1/auth/login",
            json={"email": "missing@example.com", "password": VALID_PASSWORD},
        )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": VALID_PASSWORD},
    )
    assert response.status_code == 429
