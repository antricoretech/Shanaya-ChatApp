from __future__ import annotations

import asyncio
import ssl
from types import SimpleNamespace
from uuid import uuid4

import aiosmtplib
import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from shanaya_api.auth.otp import generate_otp_code, hash_otp, verify_otp_hash
from shanaya_api.core.settings import Settings
from shanaya_api.email.service import classify_smtp_error, encrypt_outbox_payload, decrypt_outbox_payload
from shanaya_api.email.templates import DEFAULT_TEMPLATES, sanitize_template_html


def _make_settings(**overrides) -> Settings:
    defaults = {
        "db_user": "shanaya",
        "db_name": "shanaya",
        "db_password": SecretStr("test-db-pass"),
        "redis_password": SecretStr("test-redis-pass"),
        "session_secret": SecretStr("test-session-secret-32-chars-minimum-value"),
        "outbox_key": SecretStr(Fernet.generate_key().decode()),
        "private_memory_key": SecretStr(Fernet.generate_key().decode()),
        "smtp_host": "quietchat.in",
        "smtp_port": 465,
        "smtp_encryption": "ssl",
        "smtp_sender": "shanaya@quietchat.in",
        "smtp_from_name": "Shanaya",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_otp_generation_and_purpose_isolation():
    settings = _make_settings()
    code = generate_otp_code(6)
    assert len(code) == 6
    assert code.isdigit()

    reg_hash = hash_otp(settings, purpose="register_verify", email_normalized="user@example.com", code=code)
    assert verify_otp_hash(settings, purpose="register_verify", email_normalized="user@example.com", code=code, expected_hash=reg_hash)
    # Purpose isolation: same code cannot verify for password_reset
    assert not verify_otp_hash(settings, purpose="password_reset", email_normalized="user@example.com", code=code, expected_hash=reg_hash)
    # Email isolation: same code cannot verify for another email
    assert not verify_otp_hash(settings, purpose="register_verify", email_normalized="other@example.com", code=code, expected_hash=reg_hash)


def test_outbox_payload_roundtrip():
    settings = _make_settings()
    payload = {"to": "user@example.com", "subject": "Verify", "body": "Code: 123456"}
    token = encrypt_outbox_payload(settings, payload)
    assert "123456" not in token
    decoded = decrypt_outbox_payload(settings, token)
    assert decoded == payload


def test_smtp_error_classification():
    cat, _, transient = classify_smtp_error(aiosmtplib.SMTPAuthenticationError(535, "Auth failed"))
    assert cat == "auth_failed"
    assert transient is False

    cat, _, transient = classify_smtp_error(ssl.SSLCertVerificationError("certificate verify failed"))
    assert cat == "tls_certificate_error"
    assert transient is False

    cat, _, transient = classify_smtp_error(TimeoutError("timed out"))
    assert cat == "timeout"
    assert transient is True


def test_email_template_sanitization_and_defaults():
    assert len(DEFAULT_TEMPLATES) == 8
    for key in (
        "register_otp",
        "existing_verify_otp",
        "password_reset_otp",
        "email_change_otp",
        "welcome",
        "password_changed",
        "email_changed",
        "security_alert",
    ):
        assert key in DEFAULT_TEMPLATES

    cleaned = sanitize_template_html('<p onclick="alert(1)">Hello</p><script>bad()</script><a href="javascript:evil()">x</a>')
    assert "<script" not in cleaned.lower()
    assert "onclick" not in cleaned.lower()
    assert "javascript:" not in cleaned.lower()
