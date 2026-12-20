from app.core.security import hash_password
from app.models.user import User, UserRole

VALID_PASSWORD = "SyntheticPass123!"

PROFILE_PAYLOAD = {
    "title": "Synthetic Profile",
    "profile": {
        "contact": {
            "full_name": "Synthetic Candidate",
            "email": "candidate@example.com",
            "links": [],
        },
        "technical_skills": {"Languages": ["Python"]},
        "employment": [],
        "education": [],
        "projects": [],
        "certifications": [],
        "achievements": [],
        "languages": [],
        "career_preferences": {
            "target_role": "Python Engineer",
            "preferred_locations": [],
            "employment_types": [],
            "work_preferences": [],
        },
    },
}

JOB_PAYLOAD = {
    "title": "Python Engineer",
    "raw_description": "Build Python APIs.",
}


def create_approved_user(db_session, email: str) -> User:
    session, _ = db_session
    user = User(
        full_name="Synthetic User",
        email_normalized=email,
        password_hash=hash_password(VALID_PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add(user)
    session.commit()
    return user


def headers_for(client, email: str) -> dict[str, str]:
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_generate_requires_authentication(client) -> None:
    response = client.post(
        "/api/v1/resumes/generate",
        json={
            "candidate_profile_id": "0" * 36,
            "job_description_id": "0" * 36,
        },
    )
    assert response.status_code == 401


def test_generate_cross_user_resources_hidden(client, db_session) -> None:
    create_approved_user(db_session, "phase5-first@example.com")
    create_approved_user(db_session, "phase5-second@example.com")
    first_headers = headers_for(client, "phase5-first@example.com")
    second_headers = headers_for(client, "phase5-second@example.com")
    profile = client.post(
        "/api/v1/profiles",
        headers=first_headers,
        json=PROFILE_PAYLOAD,
    )
    job = client.post(
        "/api/v1/jobs",
        headers=first_headers,
        json=JOB_PAYLOAD,
    )
    response = client.post(
        "/api/v1/resumes/generate",
        headers=second_headers,
        json={
            "candidate_profile_id": profile.json()["id"],
            "job_description_id": job.json()["id"],
        },
    )
    assert response.status_code == 404
