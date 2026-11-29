"""Unit tests for cryptography, tokens, rate limiter, and CLI commands."""

from __future__ import annotations

from pathlib import Path

import jwt
import pytest
from cryptography.fernet import Fernet
from typer.testing import CliRunner

from anonix_gateway.cache.rate_limit import RateLimiter
from anonix_gateway.cli import app as cli_app
from anonix_gateway.security.crypto import (
    decrypt_secret,
    encrypt_secret,
    generate_api_key,
    hash_password,
    verify_api_key,
    verify_password,
)
from anonix_gateway.security.tokens import create_admin_token, decode_admin_token


def test_password_hashing_and_validation() -> None:
    hashed = hash_password("SecurePass123!")
    assert verify_password("SecurePass123!", hashed) is True
    assert verify_password("WrongPass", hashed) is False
    with pytest.raises(ValueError, match="8 characters"):
        hash_password("short")


def test_api_key_generation_and_constant_time_verify() -> None:
    raw, prefix, digest = generate_api_key()
    assert raw.startswith("axk_")
    assert raw.startswith(prefix)
    assert verify_api_key(raw, digest) is True
    assert verify_api_key("axk_wrong", digest) is False


def test_secret_encryption_roundtrip() -> None:
    key = Fernet.generate_key().decode("ascii")
    other_key = Fernet.generate_key().decode("ascii")
    ciphertext = encrypt_secret("upstream-bearer-secret", key)
    assert ciphertext != "upstream-bearer-secret"
    assert decrypt_secret(ciphertext, key) == "upstream-bearer-secret"
    with pytest.raises(ValueError, match="Failed to decrypt"):
        decrypt_secret(ciphertext, other_key)


def test_admin_jwt_roundtrip_and_type_check() -> None:
    secret = "test-jwt-secret-with-plenty-of-entropy-bytes"
    tok = create_admin_token(
        admin_id="adm-1",
        email="admin@example.com",
        role="platform_admin",
        tenant_id="t-1",
        secret=secret,
        ttl_minutes=5,
    )
    claims = decode_admin_token(tok, secret)
    assert claims["sub"] == "adm-1"
    assert claims["role"] == "platform_admin"

    wrong_type = jwt.encode(
        {
            "sub": "adm-1",
            "role": "platform_admin",
            "tenant_id": "t-1",
            "exp": 9999999999,
            "typ": "other",
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(jwt.InvalidTokenError):
        decode_admin_token(wrong_type, secret)


async def test_in_memory_rate_limiter_enforces_quota() -> None:
    limiter = RateLimiter(redis_url=None, limit_per_minute=2)
    assert await limiter.allow("caller-1") is True
    assert await limiter.allow("caller-1") is True
    assert await limiter.allow("caller-1") is False
    assert await limiter.allow("caller-2") is True


def test_cli_keygen_and_serve_ssl_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = CliRunner()
    res = runner.invoke(cli_app, ["keygen"])
    assert res.exit_code == 0
    assert "ANONIX_MASTER_KEY=" in res.stdout
    assert "ANONIX_ADMIN_JWT_SECRET=" in res.stdout

    monkeypatch.chdir(tmp_path)
    bad_ssl = runner.invoke(cli_app, ["serve", "--ssl-certfile", "cert.pem"])
    assert bad_ssl.exit_code != 0


async def test_control_and_data_plane_toggle_flags(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    from anonix_gateway.config import get_settings
    from anonix_gateway.main import create_app

    try:
        monkeypatch.setenv("ANONIX_CONTROL_PLANE_ENABLED", "false")
        monkeypatch.setenv("ANONIX_DATA_PLANE_ENABLED", "true")
        get_settings.cache_clear()
        data_only = create_app()
        data_paths = set(data_only.openapi()["paths"].keys())
        assert "/healthz" in data_paths
        assert "/v1/mask" in data_paths
        assert "/api/setup/status" not in data_paths
        assert "/api/admin/policies" not in data_paths
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=data_only), base_url="http://test"
        ) as client:
            assert (await client.get("/healthz")).status_code == 200
            assert (await client.get("/api/setup/status")).status_code == 404
            assert (await client.get("/")).status_code == 404

        monkeypatch.setenv("ANONIX_CONTROL_PLANE_ENABLED", "true")
        monkeypatch.setenv("ANONIX_DATA_PLANE_ENABLED", "false")
        get_settings.cache_clear()
        admin_only = create_app()
        admin_paths = set(admin_only.openapi()["paths"].keys())
        assert "/healthz" in admin_paths
        assert "/api/setup/status" in admin_paths
        assert "/api/admin/policies" in admin_paths
        assert "/v1/mask" not in admin_paths
        assert "/proxy/{full_path}" not in admin_paths
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=admin_only), base_url="http://test"
        ) as client:
            assert (await client.get("/healthz")).status_code == 200
            # mask.router is not mounted: 404 without static SPA, or 405 via GET-only SPA catch-all
            assert (await client.post("/v1/mask", json={"payload": {}})).status_code in (404, 405)
    finally:
        get_settings.cache_clear()


async def test_init_db_schema_uses_pg_advisory_lock_for_postgres(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock, MagicMock

    from anonix_gateway.db import session as db_session

    executed_sql: list[str] = []
    mock_conn = MagicMock()
    mock_conn.dialect.name = "postgresql"

    async def _fake_execute(stmt: object) -> None:
        executed_sql.append(str(stmt))

    mock_conn.execute = AsyncMock(side_effect=_fake_execute)
    mock_conn.run_sync = AsyncMock()

    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    mock_engine = MagicMock()
    mock_engine.begin.return_value = mock_cm

    monkeypatch.setattr(db_session, "get_engine", lambda: mock_engine)
    await db_session.init_db_schema()

    assert any(
        "pg_advisory_xact_lock(hashtext('anonix_gateway_schema_init'))" in s for s in executed_sql
    )
    mock_conn.run_sync.assert_awaited_once()
