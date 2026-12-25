"""Export all SQLAlchemy ORM models so Alembic and metadata discovery register every table."""

from app.models.academic import (
    AcademicCalendar,
    FacultyDetail,
    Holiday,
    StudentRecord,
    Subject,
)
from app.models.course_file import (
    AcademicYear,
    AttendanceRecord,
    AuditLog,
    CieAssessment,
    CieMark,
    CoPoMapping,
    CourseFile,
    CourseOutcome,
    Department,
    FeedbackRecord,
    SemesterRecord,
    SyllabusModule,
    SyllabusTopic,
    TimetableEntry,
)
from app.models.document import DocumentVersion, GeneratedDocument, LessonPlan
from app.models.file_extraction import ExtractedData, UploadedFile
from app.models.settings import SystemSetting
from app.models.template import Template, TemplateVersion
from app.models.user import Role, User
from app.models.workflow import ApprovalLog, ReviewerComment

__all__ = [
    "Role",
    "User",
    "Department",
    "AcademicYear",
    "SemesterRecord",
    "Template",
    "TemplateVersion",
    "UploadedFile",
    "ExtractedData",
    "FacultyDetail",
    "AcademicCalendar",
    "Holiday",
    "Subject",
    "StudentRecord",
    "CourseFile",
    "CourseOutcome",
    "SyllabusModule",
    "SyllabusTopic",
    "TimetableEntry",
    "CieAssessment",
    "CieMark",
    "AttendanceRecord",
    "CoPoMapping",
    "FeedbackRecord",
    "AuditLog",
    "LessonPlan",
    "GeneratedDocument",
    "DocumentVersion",
    "ApprovalLog",
    "ReviewerComment",
    "SystemSetting",
]
