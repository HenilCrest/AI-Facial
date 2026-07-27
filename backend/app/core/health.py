"""Health check endpoint used by M1 milestone verification.

`GET /health` (TASK-3.10) verifies database connectivity via TASK-3.3's
`get_db` dependency, for Replit's own health checks and deployment
validation (TASK-13.4).
"""

import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(response: Response, db: Session = Depends(get_db)) -> dict[str, str]:
    """Return `200` with DB status when healthy, `500`/degraded otherwise."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.error("Health check failed: database unreachable.", exc_info=True)
        response.status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return {"status": "unhealthy", "database": "unreachable"}
    return {"status": "healthy", "database": "reachable"}
