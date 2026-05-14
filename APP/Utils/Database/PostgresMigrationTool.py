from __future__ import annotations

import argparse
from collections.abc import Iterable

from sqlalchemy import MetaData, Table, inspect, select, text

from APP.Utils.Config.AppConfig import normalizeDatabaseUrl
from APP.Utils.Database.DatabaseConfig import Base, importModels
from APP.Utils.Database.MigrationConfig import _buildEngineFromUrl, _isDatabaseInitializedForEngine, upgradeDatabase


def migrateMySqlToPostgres(
    sourceDatabaseUrl: str,
    targetDatabaseUrl: str,
    prepareTarget: bool = True,
    clearTargetData: bool = False,
    batchSize: int = 500,
) -> None:
    normalizedSourceUrl = normalizeDatabaseUrl(sourceDatabaseUrl)
    normalizedTargetUrl = normalizeDatabaseUrl(targetDatabaseUrl)

    importModels()

    if not normalizedSourceUrl.startswith("mysql+pymysql://"):
        raise ValueError("The source database URL must resolve to a MySQL database.")

    if not normalizedTargetUrl.startswith("postgresql+psycopg://"):
        raise ValueError("The target database URL must resolve to a PostgreSQL database.")

    if prepareTarget:
        print("Preparing PostgreSQL schema with Alembic migrations...")
        upgradeDatabase("head", databaseUrl=normalizedTargetUrl)

    sourceEngine = _buildEngineFromUrl(normalizedSourceUrl)
    targetEngine = _buildEngineFromUrl(normalizedTargetUrl)

    try:
        if not _isDatabaseInitializedForEngine(targetEngine):
            raise RuntimeError("The target PostgreSQL database is not initialized. Run Alembic migrations first.")

        sourceInspector = inspect(sourceEngine)
        targetInspector = inspect(targetEngine)
        metadata = Base.metadata
        tableNames = [table.name for table in metadata.sorted_tables]

        missingSourceTables = [tableName for tableName in tableNames if not sourceInspector.has_table(tableName)]
        if missingSourceTables:
            raise RuntimeError(f"The source MySQL database is missing expected tables: {', '.join(missingSourceTables)}")

        missingTargetTables = [tableName for tableName in tableNames if not targetInspector.has_table(tableName)]
        if missingTargetTables:
            raise RuntimeError(f"The target PostgreSQL database is missing expected tables: {', '.join(missingTargetTables)}")

        with targetEngine.begin() as targetConnection:
            if clearTargetData:
                print("Clearing target PostgreSQL data before import...")
                for targetTable in reversed(metadata.sorted_tables):
                    targetConnection.execute(targetTable.delete())
            elif _targetHasData(targetConnection, tableNames):
                raise RuntimeError("The target PostgreSQL database already contains data. Use --clear-target-data if you want to replace it.")

        sourceMetadata = MetaData()
        copiedRowCount = 0

        with sourceEngine.connect() as sourceConnection, targetEngine.begin() as targetConnection:
            for targetTable in metadata.sorted_tables:
                sourceTable = Table(targetTable.name, sourceMetadata, autoload_with=sourceConnection)
                rows = sourceConnection.execute(select(sourceTable)).mappings()
                inserted = _copyRows(targetConnection, targetTable, rows, batchSize)
                copiedRowCount += inserted
                print(f"Copied {inserted} row(s) into {targetTable.name}")

            _resetPostgresSequences(targetConnection, metadata.sorted_tables)

        print(f"MySQL to PostgreSQL migration complete. Total rows copied: {copiedRowCount}")
        print(f"Source: {normalizedSourceUrl}")
        print(f"Target: {normalizedTargetUrl}")
    finally:
        sourceEngine.dispose()
        targetEngine.dispose()


def _copyRows(targetConnection, targetTable, rowMappings: Iterable[dict], batchSize: int) -> int:
    bufferedRows: list[dict] = []
    insertedRows = 0

    for rowMapping in rowMappings:
        bufferedRows.append(dict(rowMapping))
        if len(bufferedRows) >= batchSize:
            targetConnection.execute(targetTable.insert(), bufferedRows)
            insertedRows += len(bufferedRows)
            bufferedRows.clear()

    if bufferedRows:
        targetConnection.execute(targetTable.insert(), bufferedRows)
        insertedRows += len(bufferedRows)

    return insertedRows


def _targetHasData(targetConnection, tableNames: list[str]) -> bool:
    for tableName in tableNames:
        rowCount = targetConnection.execute(text(f'SELECT COUNT(*) FROM "{tableName}"')).scalar_one()
        if rowCount > 0:
            return True
    return False


def _resetPostgresSequences(targetConnection, tables) -> None:
    for targetTable in tables:
        primaryKeyColumns = list(targetTable.primary_key.columns)
        if len(primaryKeyColumns) != 1:
            continue

        primaryKeyColumn = primaryKeyColumns[0]
        try:
            pythonType = primaryKeyColumn.type.python_type
        except NotImplementedError:
            continue

        if pythonType is not int:
            continue

        sequenceName = targetConnection.execute(
            text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
            {
                "table_name": targetTable.name,
                "column_name": primaryKeyColumn.name,
            },
        ).scalar_one_or_none()

        if not sequenceName:
            continue

        maxValue = targetConnection.execute(
            text(f'SELECT COALESCE(MAX("{primaryKeyColumn.name}"), 0) FROM "{targetTable.name}"')
        ).scalar_one()

        if maxValue > 0:
            targetConnection.execute(text("SELECT setval(:sequence_name, :max_value, true)"), {"sequence_name": sequenceName, "max_value": maxValue})
        else:
            targetConnection.execute(text("SELECT setval(:sequence_name, 1, false)"), {"sequence_name": sequenceName})


def _buildParser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Copy data from MySQL to PostgreSQL for Backend_final")
    parser.add_argument("--source-url", required=True, help="Source MySQL URL. JDBC-style and SQLAlchemy-style URLs are both accepted.")
    parser.add_argument("--source-username", default="", help="Optional MySQL username for JDBC-style source URLs")
    parser.add_argument("--source-password", default="", help="Optional MySQL password for JDBC-style source URLs")
    parser.add_argument("--target-url", required=True, help="Target PostgreSQL URL. JDBC-style and SQLAlchemy-style URLs are both accepted.")
    parser.add_argument("--target-username", default="", help="Optional PostgreSQL username for JDBC-style target URLs")
    parser.add_argument("--target-password", default="", help="Optional PostgreSQL password for JDBC-style target URLs")
    parser.add_argument("--skip-prepare-target", action="store_true", help="Skip running Alembic migrations on the target PostgreSQL database")
    parser.add_argument("--clear-target-data", action="store_true", help="Delete existing target data before importing rows")
    parser.add_argument("--batch-size", type=int, default=500, help="Rows to insert per batch")
    return parser


def main() -> None:
    parser = _buildParser()
    args = parser.parse_args()

    sourceDatabaseUrl = normalizeDatabaseUrl(args.source_url, args.source_username, args.source_password)
    targetDatabaseUrl = normalizeDatabaseUrl(args.target_url, args.target_username, args.target_password)

    migrateMySqlToPostgres(
        sourceDatabaseUrl=sourceDatabaseUrl,
        targetDatabaseUrl=targetDatabaseUrl,
        prepareTarget=not args.skip_prepare_target,
        clearTargetData=args.clear_target_data,
        batchSize=args.batch_size,
    )


if __name__ == "__main__":
    main()
