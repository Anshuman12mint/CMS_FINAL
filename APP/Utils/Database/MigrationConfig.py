from __future__ import annotations

import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from APP.Utils.Config.AppConfig import getSettings, normalizeDatabaseUrl
from APP.Utils.Database.DatabaseConfig import getEngine, isDatabaseInitialized


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def getAlembicConfig(databaseUrl: str | None = None) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", databaseUrl or getSettings().databaseUrl)
    return config


def upgradeDatabase(revision: str = "head", databaseUrl: str | None = None) -> None:
    command.upgrade(getAlembicConfig(databaseUrl), revision)


def getHeadRevision() -> str | None:
    return ScriptDirectory.from_config(getAlembicConfig()).get_current_head()


def getCurrentDatabaseRevision(databaseUrl: str | None = None) -> str | None:
    engine = getEngine() if databaseUrl is None else _buildEngineFromUrl(databaseUrl)
    inspector = inspect(engine)

    try:
        if not inspector.has_table("alembic_version"):
            return None

        with engine.connect() as connection:
            return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
    finally:
        if databaseUrl is not None:
            engine.dispose()


def downgradeDatabase(revision: str, databaseUrl: str | None = None) -> None:
    command.downgrade(getAlembicConfig(databaseUrl), revision)


def createRevision(message: str, autogenerate: bool = False, databaseUrl: str | None = None) -> None:
    command.revision(getAlembicConfig(databaseUrl), message=message, autogenerate=autogenerate)


def showCurrentRevision(databaseUrl: str | None = None) -> None:
    command.current(getAlembicConfig(databaseUrl))


def stampDatabase(revision: str = "head", databaseUrl: str | None = None) -> None:
    command.stamp(getAlembicConfig(databaseUrl), revision)


def showDatabaseStatus(databaseUrl: str | None = None) -> None:
    engine = getEngine() if databaseUrl is None else _buildEngineFromUrl(databaseUrl)
    inspector = inspect(engine)
    schemaInitialized = isDatabaseInitialized() if databaseUrl is None else _isDatabaseInitializedForEngine(engine)
    tableCount = len(inspector.get_table_names())

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        hasAlembicTable = inspector.has_table("alembic_version")
        currentRevision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none() if hasAlembicTable else None

    print(f"database_url={databaseUrl or getSettings().databaseUrl}")
    print(f"schema_initialized={schemaInitialized}")
    print(f"table_count={tableCount}")
    print(f"alembic_version_table={'present' if hasAlembicTable else 'missing'}")
    print(f"current_revision={currentRevision or 'none'}")

    if databaseUrl is not None:
        engine.dispose()


def _buildEngineFromUrl(databaseUrl: str):
    from sqlalchemy import create_engine

    settings = getSettings()
    engineOptions: dict[str, object] = {
        "future": True,
        "pool_pre_ping": settings.dbPoolPrePing,
    }

    if databaseUrl.startswith("sqlite"):
        from sqlalchemy.pool import StaticPool

        engineOptions["connect_args"] = {"check_same_thread": False}
        if ":memory:" in databaseUrl:
            engineOptions["poolclass"] = StaticPool
    else:
        engineOptions["pool_size"] = settings.dbPoolSize
        engineOptions["max_overflow"] = settings.dbMaxOverflow
        engineOptions["pool_recycle"] = settings.dbPoolRecycleSeconds

    return create_engine(databaseUrl, **engineOptions)


def _isDatabaseInitializedForEngine(engine, requiredTables: tuple[str, ...] = ("users", "course", "student")) -> bool:
    inspector = inspect(engine)
    existingTables = set(inspector.get_table_names())
    return set(requiredTables).issubset(existingTables)


def _buildParser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Database migration helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    upgradeParser = subparsers.add_parser("upgrade", help="Upgrade the database schema")
    upgradeParser.add_argument("revision", nargs="?", default="head")

    downgradeParser = subparsers.add_parser("downgrade", help="Downgrade the database schema")
    downgradeParser.add_argument("revision")

    revisionParser = subparsers.add_parser("revision", help="Create a new migration revision")
    revisionParser.add_argument("message")
    revisionParser.add_argument("--autogenerate", action="store_true")

    subparsers.add_parser("current", help="Show the current database revision")
    stampParser = subparsers.add_parser("stamp", help="Stamp the database with a revision without running migrations")
    stampParser.add_argument("revision", nargs="?", default="head")
    subparsers.add_parser("status", help="Show database connectivity and migration status")
    parser.add_argument("--database-url", dest="databaseUrl", default=None, help="Optional database URL override")
    parser.add_argument("--database-username", dest="databaseUsername", default="", help="Optional database username for JDBC-style URLs")
    parser.add_argument("--database-password", dest="databasePassword", default="", help="Optional database password for JDBC-style URLs")
    return parser


def main() -> None:
    parser = _buildParser()
    args = parser.parse_args()

    databaseUrl = normalizeDatabaseUrl(args.databaseUrl, args.databaseUsername, args.databasePassword) if args.databaseUrl else None

    if args.command == "upgrade":
        upgradeDatabase(args.revision, databaseUrl=databaseUrl)
    elif args.command == "downgrade":
        downgradeDatabase(args.revision, databaseUrl=databaseUrl)
    elif args.command == "revision":
        createRevision(args.message, autogenerate=args.autogenerate, databaseUrl=databaseUrl)
    elif args.command == "current":
        showCurrentRevision(databaseUrl=databaseUrl)
    elif args.command == "stamp":
        stampDatabase(args.revision, databaseUrl=databaseUrl)
    elif args.command == "status":
        showDatabaseStatus(databaseUrl=databaseUrl)
    else:
        parser.error(f"Unsupported command: {args.command}")


if __name__ == "__main__":
    main()
