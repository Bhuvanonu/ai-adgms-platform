"""API route package registering all AI-ADGMS routers."""

from fastapi import APIRouter

from app.api.routes import (
    approvals,
    auth,
    calendar,
    course_files,
    export,
    reports,
    syllabus,
    templates,
    uploads,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(templates.router)
api_router.include_router(uploads.router)
api_router.include_router(syllabus.router)
api_router.include_router(calendar.router)
api_router.include_router(course_files.router)
api_router.include_router(export.router)
api_router.include_router(approvals.router)
api_router.include_router(reports.router)
