"""Development-only seed data script (TASK-2.10).

Seeds a sample user, questionnaire response, and uploaded image row
for manual local testing. Idempotent — safe to re-run, since it looks
up the seed user by a fixed marker email before inserting anything.

Not a production requirement (no source document calls for seed data);
this script must never run as part of any deployment path.

Usage:
    python -m scripts.seed_dev_data
"""

from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.db.session import SessionLocal

SEED_USER_EMAIL = "dev-seed@example.com"


def seed() -> None:
    session = SessionLocal()
    try:
        user = session.query(User).filter_by(email=SEED_USER_EMAIL).one_or_none()
        if user is not None:
            print(f"Seed user already exists ({user.id}); nothing to do.")
            return

        user = User(email=SEED_USER_EMAIL)
        session.add(user)
        session.flush()

        session.add(
            QuestionnaireResponse(
                user_id=user.id,
                responses={"skin_type": "combination", "primary_concern": "fine_lines"},
            )
        )
        session.add(
            UploadedImage(
                user_id=user.id,
                storage_reference="dev-seed/sample.jpg",
                mime_type="image/jpeg",
                file_size_bytes=204_800,
                validation_status="valid",
            )
        )
        session.commit()
        print(f"Seeded dev user {user.id} with a questionnaire response and an uploaded image.")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
