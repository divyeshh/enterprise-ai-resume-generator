import getpass
import os

from sqlalchemy import select

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.user import User, UserRole


def main() -> None:
    full_name = (
        os.getenv("ADMIN_FULL_NAME") or input("Administrator full name: ").strip()
    )
    email = os.getenv("ADMIN_EMAIL") or input("Administrator email: ").strip()
    password = os.getenv("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Administrator password: ")
        confirmation = getpass.getpass("Confirm administrator password: ")
        if password != confirmation:
            raise SystemExit("Passwords do not match")

    if len(password) < 12:
        raise SystemExit("Administrator password must contain at least 12 characters")

    normalized_email = email.strip().lower()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing = db.scalar(
            select(User).where(User.email_normalized == normalized_email)
        )
        if existing:
            if existing.role != UserRole.ADMIN:
                raise SystemExit(
                    "Refusing to promote an existing public account. "
                    "Create the administrator using a different email."
                )
            if password:
                existing.password_hash = hash_password(password)
                existing.is_active = True
                existing.is_approved = True
                db.commit()
            print("Administrator already initialized.")
            return
        db.add(
            User(
                full_name=full_name,
                email_normalized=normalized_email,
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
                is_active=True,
                is_approved=True,
            )
        )
        db.commit()
    print("First administrator initialized.")


if __name__ == "__main__":
    main()
