from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from typing import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from APP.Utils.Config.AppConfig import getSettings


class Base(DeclarativeBase):
    pass


def importModels() -> None:
    from APP.CMS_BASICS.Attendance.Attendance import Attendance  # noqa: F401
    from APP.CMS_BASICS.Course.Course import Course  # noqa: F401
    from APP.CMS_BASICS.fees.Fee import Fee  # noqa: F401
    from APP.CMS_extras.ChatBot.AssistantProfile import AssistantProfile  # noqa: F401
    from APP.CMS_extras.ChatBot.ChatMessage import ChatMessage  # noqa: F401
    from APP.CMS_extras.ChatBot.ChatSession import ChatSession  # noqa: F401
    from APP.CMS_extras.ChatBot.KnowledgeChunk import KnowledgeChunk  # noqa: F401
    from APP.CMS_extras.ChatBot.KnowledgeDocument import KnowledgeDocument  # noqa: F401
    from APP.CMS_BASICS.Marks.StudentMark import StudentMark  # noqa: F401
    from APP.CMS_extras.Communication.Meeting.MeetingArtifact import MeetingArtifact  # noqa: F401
    from APP.CMS_extras.Communication.Meeting.Meeting import Meeting  # noqa: F401
    from APP.CMS_extras.Communication.Meeting.MeetingRecording import MeetingRecording  # noqa: F401
    from APP.CMS_extras.Communication.Messages.MeetingMessage import MeetingMessage  # noqa: F401
    from APP.CMS_extras.Communication.Meeting.MeetingParticipant import MeetingParticipant  # noqa: F401
    from APP.CMS_BASICS.Login_resister.RegistrationChallenge import RegistrationChallenge  # noqa: F401
    from APP.CMS_BASICS.Login_resister.RefreshToken import RefreshToken  # noqa: F401
    from APP.CMS_BASICS.Staff.Staff import Staff  # noqa: F401
    from APP.CMS_BASICS.Student.Student import Student  # noqa: F401
    from APP.CMS_BASICS.Subject.Subject import Subject  # noqa: F401
    from APP.CMS_BASICS.Teacher.Teacher import Teacher  # noqa: F401
    from APP.CMS_BASICS.Teacher.TeacherCourse import TeacherCourse  # noqa: F401
    from APP.CMS_BASICS.Teacher.TeacherSubject import TeacherSubject  # noqa: F401
    from APP.CMS_BASICS.Login_resister.User import User  # noqa: F401


@lru_cache(maxsize=1)
def getEngine() -> Engine:
    settings = getSettings()
    engineOptions: dict[str, object] = {
        "future": True,
        "pool_pre_ping": settings.dbPoolPrePing,
    }

    if settings.databaseUrl.startswith("sqlite"):
        engineOptions["connect_args"] = {"check_same_thread": False}
        if ":memory:" in settings.databaseUrl:
            engineOptions["poolclass"] = StaticPool
    else:
        engineOptions["pool_size"] = settings.dbPoolSize
        engineOptions["max_overflow"] = settings.dbMaxOverflow
        engineOptions["pool_recycle"] = settings.dbPoolRecycleSeconds

    return create_engine(settings.databaseUrl, **engineOptions)


@lru_cache(maxsize=1)
def getSessionFactory():
    return sessionmaker(bind=getEngine(), autoflush=False, autocommit=False, expire_on_commit=False, future=True)


def initializeDatabase() -> None:
    importModels()
    Base.metadata.create_all(bind=getEngine())


def checkDatabaseConnection() -> None:
    with getEngine().connect() as connection:
        connection.execute(text("SELECT 1"))


def isDatabaseInitialized(requiredTables: tuple[str, ...] = ("users", "course", "student")) -> bool:
    importModels()
    inspector = inspect(getEngine())
    existingTables = set(inspector.get_table_names())
    return set(requiredTables).issubset(existingTables)


def disposeDatabaseEngine() -> None:
    try:
        engine = getEngine()
    except Exception:
        getSessionFactory.cache_clear()
        getEngine.cache_clear()
        return

    engine.dispose()
    getSessionFactory.cache_clear()
    getEngine.cache_clear()


def resetDatabaseState() -> None:
    disposeDatabaseEngine()


def getDbSession() -> Generator[Session, None, None]:
    session = getSessionFactory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def sessionContext() -> Generator[Session, None, None]:
    session = getSessionFactory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
