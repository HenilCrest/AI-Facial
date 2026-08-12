"""Import every ORM model so Base.metadata is fully populated for
Alembic autogenerate (see alembic/env.py) and for app startup.
"""

from app.db.models.analysis_derived_asset import AnalysisDerivedAsset  # noqa: F401
from app.db.models.before_after_asset import BeforeAfterAsset  # noqa: F401
from app.db.models.facial_analysis import FacialAnalysis  # noqa: F401
from app.db.models.payment import Payment  # noqa: F401
from app.db.models.pose_capture_set import PoseCaptureSet  # noqa: F401
from app.db.models.pose_image import PoseImage  # noqa: F401
from app.db.models.questionnaire_response import QuestionnaireResponse  # noqa: F401
from app.db.models.report_file import ReportFile  # noqa: F401
from app.db.models.uploaded_image import UploadedImage  # noqa: F401
from app.db.models.user import User  # noqa: F401
