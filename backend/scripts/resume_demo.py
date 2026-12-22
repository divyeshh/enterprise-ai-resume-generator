import asyncio
import json
import os
import tempfile
import time

from dotenv import dotenv_values

PASSWORD = "SyntheticDemo123!"


def main() -> int:
    root = __import__("pathlib").Path(__file__).resolve().parents[2]
    env_values = dotenv_values(root / ".env")
    provider = os.getenv("LLM_PROVIDER") or env_values.get("LLM_PROVIDER")
    if provider not in {"groq", "ollama"}:
        print("Set LLM_PROVIDER=groq or LLM_PROVIDER=ollama for live demonstration.")
        return 2

    with tempfile.TemporaryDirectory() as temp_dir:
        database_url = f"sqlite:///{temp_dir}/phase5-live.db"
        os.environ["DATABASE_URL"] = database_url
        os.environ.setdefault("JWT_SECRET", "phase5-live-secret-at-least-32-characters")

        from fastapi.testclient import TestClient

        from app.core.config import get_settings
        from app.core.security import hash_password
        from app.db.base import Base
        from app.db.session import SessionLocal, engine
        from app.main import app
        from app.models.user import User, UserRole

        get_settings.cache_clear()
        Base.metadata.create_all(bind=engine)

        with SessionLocal() as db:
            user = User(
                full_name="Synthetic Demonstration User",
                email_normalized="phase5.synthetic@example.com",
                password_hash=hash_password(PASSWORD),
                role=UserRole.USER,
                is_active=True,
                is_approved=True,
            )
            db.add(user)
            db.commit()

        with tempfile.TemporaryDirectory() as _:
            profile_payload = json.load(
                open(
                    "../examples/synthetic_candidate_profile.json",
                    encoding="utf-8",
                )
            )
            job_payload = json.load(
                open(
                    "../examples/synthetic_job_description.json",
                    encoding="utf-8",
                )
            )

        with TestClient(app) as client:
            login = client.post(
                "/api/v1/auth/login",
                json={
                    "email": "phase5.synthetic@example.com",
                    "password": PASSWORD,
                },
            )
            if login.status_code != 200:
                print("Synthetic login failed.")
                return 1
            headers = {
                "Authorization": f"Bearer {login.json()['access_token']}"
            }
            profile = client.post(
                "/api/v1/profiles",
                headers=headers,
                json=profile_payload,
            )
            job = client.post(
                "/api/v1/jobs",
                headers=headers,
                json=job_payload,
            )
            if profile.status_code != 201 or job.status_code != 201:
                print("Synthetic profile/job creation failed.")
                return 1

            started = time.monotonic()
            generated = client.post(
                "/api/v1/resumes/generate",
                headers=headers,
                json={
                    "candidate_profile_id": profile.json()["id"],
                    "job_description_id": job.json()["id"],
                    "resume_title": "Synthetic Senior Python Resume",
                },
            )
            if generated.status_code != 202:
                print(f"Generation rejected: {generated.status_code}")
                engine.dispose()
                return 1

            generation_id = generated.json()["generation_id"]
            for _ in range(960):
                result = client.get(
                    f"/api/v1/resumes/{generation_id}",
                    headers=headers,
                )
                if result.status_code == 200:
                    body = result.json()
                    if body["generation_status"] not in {"pending", "running"}:
                        export_result = None
                        if body["generation_status"] == "completed":
                            from app.export.mcp_client import MCPClientService

                            mcp = MCPClientService(timeout_seconds=30)
                            pdf = asyncio.run(
                                mcp.export_document(
                                    tool_name="generate_resume_pdf",
                                    resume=body["resume_json"],
                                    template_id="ats_professional",
                                    correlation_id=body["id"],
                                )
                            )
                            docx = asyncio.run(
                                mcp.export_document(
                                    tool_name="generate_resume_docx",
                                    resume=body["resume_json"],
                                    template_id="ats_professional",
                                    correlation_id=body["id"],
                                )
                            )
                            output_dir = root = __import__("pathlib").Path(
                                __file__
                            ).resolve().parents[2] / "generated_documents"
                            output_dir.mkdir(parents=True, exist_ok=True)
                            (output_dir / "live_groq_resume.pdf").write_bytes(
                                pdf["bytes"]
                            )
                            (output_dir / "live_groq_resume.docx").write_bytes(
                                docx["bytes"]
                            )
                            export_result = {
                                "pdf_size": len(pdf["bytes"]),
                                "docx_size": len(docx["bytes"]),
                            }
                        print(
                            json.dumps(
                                {
                                    "generation_id": generation_id,
                                    "generation_status": body["generation_status"],
                                    "total_duration_seconds": round(
                                        time.monotonic() - started,
                                        3,
                                    ),
                                    "resume": body.get("resume_json"),
                                    "ats_evaluation": body.get("ats_evaluation"),
                                    "review": body.get("review_results"),
                                    "execution_metadata": body.get(
                                        "execution_metadata"
                                    ),
                                    "export": export_result,
                                },
                                indent=2,
                            )
                        )
                        engine.dispose()
                        return 0 if body["generation_status"] == "completed" else 1
                time.sleep(1)
            print("Synthetic generation timed out.")
            engine.dispose()
            return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
