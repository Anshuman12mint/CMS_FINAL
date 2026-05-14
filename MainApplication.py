from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from APP.CMS_BASICS.Admission.AdmissionController import router as admissionRouter
from APP.CMS_BASICS.Attendance.AttendanceController import router as attendanceRouter
from APP.CMS_BASICS.Login_resister.AuthController import router as authRouter
from APP.Utils.Api.ApiSchemas import HealthResponse, ReadinessResponse
from APP.Utils.Config.AppConfig import getSettings
from APP.Utils.Config.SecurityConfig import configureSecurity
from APP.CMS_BASICS.Course.CourseController import router as courseRouter
from APP.CMS_BASICS.dashbordbyusers.DashboardController import router as dashboardRouter
from APP.Utils.Database.BootstrapAdminInitializer import BootstrapAdminInitializer
from APP.Utils.Database.DatabaseConfig import (
    checkDatabaseConnection,
    disposeDatabaseEngine,
    initializeDatabase,
    isDatabaseInitialized,
    sessionContext,
)
from APP.Utils.Database.MigrationConfig import getCurrentDatabaseRevision, getHeadRevision, upgradeDatabase
from APP.Utils.Observability.LoggingConfig import configureLogging
from APP.CMS_BASICS.fees.FeeController import router as feeRouter
from APP.CMS_BASICS.Marks.StudentMarkController import router as markRouter
from APP.CMS_extras.Communication.Meeting.MeetingController import router as meetingRouter
from APP.CMS_BASICS.Reports.ReportController import router as reportRouter
from APP.CMS_BASICS.Staff.StaffController import router as staffRouter
from APP.CMS_BASICS.Student.StudentController import router as studentRouter
from APP.CMS_BASICS.Subject.SubjectController import router as subjectRouter
from APP.CMS_BASICS.Teacher.TeacherController import router as teacherRouter
from APP.CMS_BASICS.Login_resister.UserController import router as userRouter


configureLogging(force=True)
logger = logging.getLogger(__name__)
UI_STATIC_DIR = Path(__file__).resolve().parent / "ui_static"


ROUTERS = (
    authRouter,
    userRouter,
    courseRouter,
    subjectRouter,
    studentRouter,
    admissionRouter,
    attendanceRouter,
    feeRouter,
    markRouter,
    staffRouter,
    teacherRouter,
    dashboardRouter,
    reportRouter,
    meetingRouter,
)


def initializeApplicationData() -> None:
    settings = getSettings()
    checkDatabaseConnection()

    if settings.runMigrationsOnStartup:
        logger.info("database_migrations_starting")
        upgradeDatabase("head")
    elif settings.autoInitializeSchema:
        logger.warning("database_schema_auto_initialization_enabled")
        initializeDatabase()
    elif not isDatabaseInitialized():
        raise RuntimeError("Database schema is not initialized. Run 'alembic upgrade head' before starting the API.")
    else:
        currentRevision = getCurrentDatabaseRevision()
        headRevision = getHeadRevision()
        if currentRevision != headRevision:
            raise RuntimeError(
                "Database schema is out of date. "
                f"Current revision: {currentRevision or 'none'}. "
                f"Expected revision: {headRevision or 'unknown'}. "
                "Run 'alembic upgrade head' before starting the API."
            )

    if settings.bootstrapAdminEnabled:
        with sessionContext() as session:
            BootstrapAdminInitializer(session).run()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = getSettings()
    logger.info("application_starting env=%s version=%s", settings.appEnv, settings.appVersion)
    initializeApplicationData()
    try:
        yield
    finally:
        logger.info("application_stopping")
        disposeDatabaseEngine()


def createApp() -> FastAPI:
    settings = getSettings()
    app = FastAPI(
        title=settings.appName,
        version=settings.appVersion,
        docs_url=settings.docsUrl,
        redoc_url=settings.redocUrl,
        openapi_url=settings.openapiUrl,
        lifespan=lifespan,
    )
    configureSecurity(app)

    for router in ROUTERS:
        app.include_router(router)

    @app.get("/health/live", response_model=HealthResponse, tags=["system"])
    def liveHealth() -> HealthResponse:
        currentSettings = getSettings()
        return HealthResponse(
            status="ok",
            service=currentSettings.appName,
            environment=currentSettings.appEnv,
            version=currentSettings.appVersion,
        )

    @app.get("/health/ready", response_model=ReadinessResponse, tags=["system"])
    def readinessHealth() -> ReadinessResponse:
        currentSettings = getSettings()
        checkDatabaseConnection()
        return ReadinessResponse(
            status="ok",
            service=currentSettings.appName,
            environment=currentSettings.appEnv,
            version=currentSettings.appVersion,
            database="ok",
        )

    @app.get("/health", response_model=HealthResponse, tags=["system"], deprecated=True)
    def legacyHealth() -> HealthResponse:
        return liveHealth()

    if UI_STATIC_DIR.exists():
        app.mount("/", StaticFiles(directory=UI_STATIC_DIR, html=True), name="ui")
    else:
        logger.warning("ui_static directory is missing; browser ui was not mounted")

    return app


app = createApp()


if __name__ == "__main__":
    import uvicorn

    settings = getSettings()
    uvicorn.run("MainApplication:app", host=settings.serverHost, port=settings.serverPort, reload=False)
