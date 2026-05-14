from __future__ import annotations

import re
from datetime import datetime, timezone
from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_JWT_SECRET = "change-this-secret-key-change-this-secret-key"


def normalizeDatabaseUrl(rawUrl: str, username: str = "", password: str = "") -> str:
    raw = (rawUrl or "").strip()
    normalizedUsername = (username or "").strip()
    normalizedPassword = (password or "").strip()

    if raw.startswith("jdbc:mysql://"):
        hostAndDatabase = raw.removeprefix("jdbc:mysql://")
        auth = quote_plus(normalizedUsername)
        if normalizedPassword:
            auth = f"{auth}:{quote_plus(normalizedPassword)}"
        return f"mysql+pymysql://{auth}@{hostAndDatabase}"

    if raw.startswith("mysql://"):
        return raw.replace("mysql://", "mysql+pymysql://", 1)

    if raw.startswith("jdbc:postgresql://"):
        hostAndDatabase = raw.removeprefix("jdbc:postgresql://")
        auth = quote_plus(normalizedUsername)
        if normalizedPassword:
            auth = f"{auth}:{quote_plus(normalizedPassword)}"
        return f"postgresql+psycopg://{auth}@{hostAndDatabase}"

    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql+psycopg://", 1)

    if raw.startswith("postgresql://"):
        return raw.replace("postgresql://", "postgresql+psycopg://", 1)

    return raw


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    appName: str = "college-management-backend"
    appVersion: str = Field(default="1.0.0", validation_alias="APP_VERSION")
    appEnv: Literal["development", "test", "staging", "production"] = Field(default="development", validation_alias="APP_ENV")
    serverHost: str = Field(default="0.0.0.0", validation_alias="SERVER_HOST")
    serverPort: int = Field(default=8000, validation_alias="SERVER_PORT")
    logLevel: str = Field(default="INFO", validation_alias="LOG_LEVEL")
    docsEnabled: bool = Field(default=True, validation_alias="DOCS_ENABLED")
    trustedHosts: str = Field(default="localhost,127.0.0.1,::1,testserver", validation_alias="TRUSTED_HOSTS")
    dbUrl: str = Field(default="jdbc:mysql://localhost:3306/collegemanagement_system", validation_alias="DB_URL")
    dbUsername: str = Field(default="root", validation_alias="DB_USERNAME")
    dbPassword: str = Field(default="", validation_alias="DB_PASSWORD")
    dbPoolSize: int = Field(default=10, validation_alias="DB_POOL_SIZE")
    dbMaxOverflow: int = Field(default=20, validation_alias="DB_MAX_OVERFLOW")
    dbPoolRecycleSeconds: int = Field(default=1800, validation_alias="DB_POOL_RECYCLE_SECONDS")
    dbPoolPrePing: bool = Field(default=True, validation_alias="DB_POOL_PRE_PING")
    autoInitializeSchema: bool = Field(default=False, validation_alias="AUTO_INITIALIZE_SCHEMA")
    runMigrationsOnStartup: bool = Field(default=False, validation_alias="RUN_MIGRATIONS_ON_STARTUP")
    jwtSecret: str = Field(
        default=DEFAULT_JWT_SECRET,
        validation_alias="JWT_SECRET",
    )
    jwtExpirationMinutes: int = Field(default=120, validation_alias="JWT_EXPIRATION_MINUTES")
    registrationChallengeExpirationMinutes: int = Field(default=15, validation_alias="REGISTRATION_CHALLENGE_EXPIRATION_MINUTES")
    refreshTokenExpirationDays: int = Field(default=14, validation_alias="REFRESH_TOKEN_EXPIRATION_DAYS")
    maxActiveRefreshTokensPerUser: int = Field(default=5, validation_alias="MAX_ACTIVE_REFRESH_TOKENS_PER_USER")
    jwtIssuer: str = Field(default="college-management-backend", validation_alias="JWT_ISSUER")
    jwtAudience: str = Field(default="college-management-clients", validation_alias="JWT_AUDIENCE")
    jwtLeewaySeconds: int = Field(default=5, validation_alias="JWT_LEEWAY_SECONDS")
    loginRateLimitWindowSeconds: int = Field(default=300, validation_alias="LOGIN_RATE_LIMIT_WINDOW_SECONDS")
    loginRateLimitMaxAttempts: int = Field(default=5, validation_alias="LOGIN_RATE_LIMIT_MAX_ATTEMPTS")
    loginRateLimitLockoutSeconds: int = Field(default=900, validation_alias="LOGIN_RATE_LIMIT_LOCKOUT_SECONDS")
    corsAllowedOriginPatterns: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        validation_alias="CORS_ALLOWED_ORIGIN_PATTERNS",
    )
    requestIdHeaderName: str = Field(default="X-Request-ID", validation_alias="REQUEST_ID_HEADER_NAME")
    meetingsProvider: str = Field(default="Jitsi", validation_alias="MEETINGS_PROVIDER")
    meetingsJitsiBaseUrl: str = Field(default="https://meet.jit.si", validation_alias="MEETINGS_JITSI_BASE_URL")
    bootstrapAdminEnabled: bool = Field(default=False, validation_alias="BOOTSTRAP_ADMIN_ENABLED")
    bootstrapAdminUsername: str = Field(default="admin", validation_alias="BOOTSTRAP_ADMIN_USERNAME")
    bootstrapAdminPassword: str = Field(default="admin123", validation_alias="BOOTSTRAP_ADMIN_PASSWORD")
    bootstrapAdminEmail: str = Field(default="admin@college.com", validation_alias="BOOTSTRAP_ADMIN_EMAIL")

    @model_validator(mode="after")
    def validateProductionSafety(self) -> Settings:
        if self.jwtExpirationMinutes <= 0:
            raise ValueError("JWT_EXPIRATION_MINUTES must be greater than zero")

        if self.refreshTokenExpirationDays <= 0:
            raise ValueError("REFRESH_TOKEN_EXPIRATION_DAYS must be greater than zero")

        if self.registrationChallengeExpirationMinutes <= 0:
            raise ValueError("REGISTRATION_CHALLENGE_EXPIRATION_MINUTES must be greater than zero")

        if self.maxActiveRefreshTokensPerUser <= 0:
            raise ValueError("MAX_ACTIVE_REFRESH_TOKENS_PER_USER must be greater than zero")

        if self.loginRateLimitWindowSeconds <= 0:
            raise ValueError("LOGIN_RATE_LIMIT_WINDOW_SECONDS must be greater than zero")

        if self.loginRateLimitMaxAttempts <= 0:
            raise ValueError("LOGIN_RATE_LIMIT_MAX_ATTEMPTS must be greater than zero")

        if self.loginRateLimitLockoutSeconds <= 0:
            raise ValueError("LOGIN_RATE_LIMIT_LOCKOUT_SECONDS must be greater than zero")

        if self.dbPoolSize <= 0:
            raise ValueError("DB_POOL_SIZE must be greater than zero")

        if self.dbMaxOverflow < 0:
            raise ValueError("DB_MAX_OVERFLOW must be zero or greater")

        if self.appEnv == "production":
            if not self.jwtSecret.strip() or self.jwtSecret == DEFAULT_JWT_SECRET:
                raise ValueError("JWT_SECRET must be set to a non-default value in production")
            if not self.corsAllowedOriginPatterns.strip() or self.corsAllowedOriginPatterns.strip() == "*":
                raise ValueError("CORS_ALLOWED_ORIGIN_PATTERNS cannot be '*' in production")
            if self.bootstrapAdminEnabled:
                raise ValueError("BOOTSTRAP_ADMIN_ENABLED must be false in production")
            if self.autoInitializeSchema:
                raise ValueError("AUTO_INITIALIZE_SCHEMA must be false in production")
            if "*" in self.trustedHostsList:
                raise ValueError("TRUSTED_HOSTS cannot contain '*' in production")

        return self

    @property
    def databaseUrl(self) -> str:
        return normalizeDatabaseUrl(self.dbUrl, self.dbUsername, self.dbPassword)

    @property
    def isProduction(self) -> bool:
        return self.appEnv == "production"

    @property
    def docsUrl(self) -> str | None:
        return "/docs" if self.docsEnabled else None

    @property
    def redocUrl(self) -> str | None:
        return "/redoc" if self.docsEnabled else None

    @property
    def openapiUrl(self) -> str | None:
        return "/openapi.json" if self.docsEnabled else None

    @property
    def allowedOriginRegex(self) -> str | None:
        patterns = [item.strip() for item in self.corsAllowedOriginPatterns.split(",") if item.strip()]
        if self.appEnv != "production":
            patterns.extend(
                [
                    "http://localhost:*",
                    "http://127.0.0.1:*",
                    "https://localhost:*",
                    "https://127.0.0.1:*",
                    "null",
                ]
            )
        if not patterns:
            return None
        deduplicatedPatterns = list(dict.fromkeys(patterns))
        escaped = [re.escape(item).replace("\\*", ".*") for item in deduplicatedPatterns]
        return "^(" + "|".join(escaped) + ")$"

    @property
    def trustedHostsList(self) -> list[str]:
        return [item.strip() for item in self.trustedHosts.split(",") if item.strip()]


@lru_cache(maxsize=1)
def getSettings() -> Settings:
    return Settings()


def clearSettingsCache() -> None:
    getSettings.cache_clear()


def utcNow() -> datetime:
    return datetime.now(timezone.utc)
