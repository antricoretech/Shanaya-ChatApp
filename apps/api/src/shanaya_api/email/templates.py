"""Branded HTML and plain-text transactional email templates with safe sanitization."""
from __future__ import annotations

import html
import re
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import EmailTemplate, EmailTemplateVersion, utcnow

_SCRIPT_TAG_RE = re.compile(r"<\s*(?:script|iframe|object|embed|form)[^>]*>[\s\S]*?<\s*/\s*(?:script|iframe|object|embed|form)\s*>", re.I)
_EVENT_ATTR_RE = re.compile(r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
_JS_URI_RE = re.compile(r"(?:javascript|vbscript|data:text/html)\s*:", re.I)


def sanitize_template_html(raw_html: str) -> str:
    cleaned = _SCRIPT_TAG_RE.sub("", raw_html)
    cleaned = _EVENT_ATTR_RE.sub("", cleaned)
    cleaned = _JS_URI_RE.sub("blocked:", cleaned)
    return cleaned


def _wrap_branded_html(title: str, preheader: str, inner_html: str, *, website_url: str = "https://shanaya.quietchat.in") -> str:
    safe_title = html.escape(title)
    safe_preheader = html.escape(preheader)
    safe_url = html.escape(website_url.rstrip("/"))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title}</title>
</head>
<body style="margin:0;padding:0;background-color:#17131E;color:#F2EDE9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;">{safe_preheader}</div>
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#17131E;padding:28px 14px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background-color:#231B2E;border:1px solid rgba(213,174,120,0.28);border-radius:24px;overflow:hidden;">
          <tr>
            <td style="padding:28px 28px 20px;background:linear-gradient(135deg,#35253F 0%,#1E1629 100%);border-bottom:1px solid rgba(242,237,233,0.10);text-align:center;">
              <img src="{safe_url}/icon-192.png" alt="Shanaya" width="48" height="48" style="display:inline-block;border-radius:14px;border:1px solid rgba(213,174,120,0.45);margin-bottom:10px;" />
              <div style="font-family:Georgia,'Times New Roman',serif;font-size:24px;font-weight:600;letter-spacing:0.04em;color:#F2EDE9;">Shanaya</div>
              <div style="font-size:11px;letter-spacing:0.18em;text-transform:uppercase;color:#D5AE78;margin-top:4px;">Private Sanctuary</div>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;font-size:15px;line-height:1.65;color:#F2EDE9;">
              {inner_html}
            </td>
          </tr>
          <tr>
            <td style="padding:18px 28px 24px;background-color:#1A1423;border-top:1px solid rgba(242,237,233,0.08);text-align:center;font-size:12px;line-height:1.5;color:#B7A9BA;">
              <div>Sent by <strong style="color:#F2EDE9;">Shanaya</strong> &middot; <a href="{safe_url}" style="color:#C77D96;text-decoration:none;">{safe_url}</a></div>
              <div style="margin-top:6px;">This is an automated security and account message. Never share your verification code with anyone.</div>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _otp_block_html() -> str:
    return """<div style="margin:22px 0;padding:18px 20px;background-color:#35253F;border:1px solid rgba(199,125,150,0.45);border-radius:16px;text-align:center;">
  <div style="font-size:11px;letter-spacing:0.16em;text-transform:uppercase;color:#D5AE78;margin-bottom:8px;">Your Verification Code</div>
  <div style="font-family:'Courier New',Courier,monospace;font-size:34px;font-weight:700;letter-spacing:0.28em;color:#F2EDE9;">{{otp_code}}</div>
  <div style="font-size:12px;color:#B7A9BA;margin-top:10px;">Expires in <strong style="color:#F2EDE9;">{{expiry_minutes}} minutes</strong> &middot; Single use only</div>
</div>"""


DEFAULT_TEMPLATES: dict[str, dict[str, Any]] = {
    "register_otp": {
        "name": "New Registration Verification OTP",
        "description": "Sent with a 6-digit OTP when a new user registers an account.",
        "subject": "Verify your Shanaya account — Code {{otp_code}}",
        "required_placeholders": ["{{otp_code}}", "{{expiry_minutes}}"],
        "html_body": _wrap_branded_html(
            "Verify your Shanaya account",
            "Use your 6-digit verification code to activate your Shanaya account.",
            f"""<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">Welcome, {{{{display_name}}}}</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">Enter the 6-digit verification code below to verify your email address and activate your private Shanaya account.</p>
{_otp_block_html()}
<p style="margin:14px 0 0;font-size:13px;color:#B7A9BA;">If you did not create a Shanaya account, you can safely ignore this email. No account will be activated without verification.</p>""",
        ),
        "text_body": (
            "Welcome to Shanaya, {{display_name}}!\n\n"
            "Your 6-digit email verification code is: {{otp_code}}\n"
            "This code expires in {{expiry_minutes}} minutes and can only be used once.\n\n"
            "If you did not request this registration, please ignore this message.\n"
            "Website: {{website_url}}"
        ),
    },
    "existing_verify_otp": {
        "name": "Existing Account Email Verification",
        "description": "Sent when an existing unverified user requests email verification from their profile.",
        "subject": "Confirm your email address — Code {{otp_code}}",
        "required_placeholders": ["{{otp_code}}", "{{expiry_minutes}}"],
        "html_body": _wrap_branded_html(
            "Confirm your email address",
            "Verify your email address on your Shanaya profile.",
            f"""<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">Verify your email</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">Hi {{{{display_name}}}}, enter this verification code in your Shanaya Profile to mark your email address as verified.</p>
{_otp_block_html()}
<p style="margin:14px 0 0;font-size:13px;color:#B7A9BA;">If you did not request this verification, please review your active sessions in Profile.</p>""",
        ),
        "text_body": (
            "Hi {{display_name}},\n\n"
            "Your Shanaya email verification code is: {{otp_code}}\n"
            "This code expires in {{expiry_minutes}} minutes and can only be used once.\n\n"
            "Website: {{website_url}}"
        ),
    },
    "password_reset_otp": {
        "name": "Password Recovery OTP",
        "description": "Sent when a user requests a password reset code.",
        "subject": "Reset your Shanaya password — Code {{otp_code}}",
        "required_placeholders": ["{{otp_code}}", "{{expiry_minutes}}"],
        "html_body": _wrap_branded_html(
            "Reset your Shanaya password",
            "Your 6-digit password recovery code.",
            f"""<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">Password recovery</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">We received a request to reset the password for your Shanaya account. Enter this code to continue:</p>
{_otp_block_html()}
<p style="margin:14px 0 0;font-size:13px;color:#B7A9BA;">If you did not request a password reset, ignore this email—your current password remains unchanged.</p>""",
        ),
        "text_body": (
            "Shanaya Password Recovery\n\n"
            "Your 6-digit password reset code is: {{otp_code}}\n"
            "This code expires in {{expiry_minutes}} minutes and can only be used once.\n\n"
            "If you did not request this reset, ignore this message.\n"
            "Website: {{website_url}}"
        ),
    },
    "email_change_otp": {
        "name": "Email Address Change OTP",
        "description": "Sent to the new email address when a user requests to update their email.",
        "subject": "Confirm your new Shanaya email — Code {{otp_code}}",
        "required_placeholders": ["{{otp_code}}", "{{expiry_minutes}}"],
        "html_body": _wrap_branded_html(
            "Confirm your new email",
            "Verify your new email address for Shanaya.",
            f"""<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">Confirm email change</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">Hi {{{{display_name}}}}, enter this code to verify your new email address for your Shanaya account:</p>
{_otp_block_html()}
<p style="margin:14px 0 0;font-size:13px;color:#B7A9BA;">If you did not initiate this change, do not share this code and sign in to secure your account immediately.</p>""",
        ),
        "text_body": (
            "Confirm your new Shanaya email\n\n"
            "Your verification code is: {{otp_code}}\n"
            "Expires in {{expiry_minutes}} minutes.\n\n"
            "Website: {{website_url}}"
        ),
    },
    "welcome": {
        "name": "Registration Welcome Email",
        "description": "Sent once after a new user completes email verification and activates their account.",
        "subject": "Welcome to Shanaya, {{display_name}}",
        "required_placeholders": ["{{display_name}}"],
        "html_body": _wrap_branded_html(
            "Welcome to Shanaya",
            "Your private Shanaya account is now verified and active.",
            """<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">Welcome to your private world, {{display_name}}</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">Your email is verified and your account is active. You can now explore Discover, unlock exclusive Moments, and start your private conversations anytime.</p>
<div style="margin:22px 0;text-align:center;">
  <a href="{{website_url}}/home" style="display:inline-block;padding:12px 26px;background-color:#C77D96;color:#17131E;font-weight:700;font-size:14px;text-decoration:none;border-radius:999px;">Enter Shanaya</a>
</div>""",
        ),
        "text_body": (
            "Welcome to Shanaya, {{display_name}}!\n\n"
            "Your email is verified and your account is now active.\n"
            "Visit {{website_url}}/home to begin.\n"
        ),
    },
    "password_changed": {
        "name": "Password Change Confirmation",
        "description": "Sent when a user updates or resets their account password.",
        "subject": "Your Shanaya password was changed",
        "required_placeholders": ["{{display_name}}"],
        "html_body": _wrap_branded_html(
            "Password changed",
            "Security confirmation: your Shanaya account password was updated.",
            """<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">Password updated</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">Hi {{display_name}}, your Shanaya account password was just changed. Active sessions on other devices have been signed out for your security.</p>
<p style="margin:0;font-size:13px;color:#B7A9BA;">If you did not make this change, reset your password immediately at <a href="{{website_url}}/forgot-password" style="color:#C77D96;">{{website_url}}/forgot-password</a>.</p>""",
        ),
        "text_body": (
            "Hi {{display_name}},\n\n"
            "Your Shanaya account password was just changed. Other active sessions were signed out.\n"
            "If this wasn't you, reset your password immediately at {{website_url}}/forgot-password\n"
        ),
    },
    "email_changed": {
        "name": "Email Address Change Notification",
        "description": "Security notification sent when an account email address is updated.",
        "subject": "Your Shanaya email address was updated",
        "required_placeholders": ["{{display_name}}"],
        "html_body": _wrap_branded_html(
            "Email address updated",
            "Security notification: your Shanaya email address was changed.",
            """<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">Email address changed</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">Hi {{display_name}}, the email address on your Shanaya account was updated to <strong style="color:#F2EDE9;">{{new_email}}</strong>.</p>
<p style="margin:0;font-size:13px;color:#B7A9BA;">If you did not authorize this change, please contact support immediately at <a href="{{website_url}}/legal/support" style="color:#C77D96;">{{website_url}}/legal/support</a>.</p>""",
        ),
        "text_body": (
            "Hi {{display_name}},\n\n"
            "The email address on your Shanaya account was updated to {{new_email}}.\n"
            "If you did not authorize this change, contact support immediately at {{website_url}}/legal/support\n"
        ),
    },
    "security_alert": {
        "name": "Account Security Notification",
        "description": "Sent for critical account security events such as session revocation or suspension.",
        "subject": "Shanaya security notice: {{event_title}}",
        "required_placeholders": ["{{event_title}}", "{{event_detail}}"],
        "html_body": _wrap_branded_html(
            "Security notice",
            "Important security update for your Shanaya account.",
            """<h1 style="margin:0 0 12px;font-family:Georgia,serif;font-size:22px;font-weight:600;color:#F2EDE9;">{{event_title}}</h1>
<p style="margin:0 0 14px;color:#D8CEE0;">{{event_detail}}</p>
<p style="margin:0;font-size:13px;color:#B7A9BA;">You can review your active sessions and security settings anytime in your Profile.</p>""",
        ),
        "text_body": (
            "Shanaya Security Notice: {{event_title}}\n\n"
            "{{event_detail}}\n\n"
            "Website: {{website_url}}"
        ),
    },
}


async def ensure_default_templates(db: AsyncSession) -> list[EmailTemplate]:
    existing = {
        row.template_key: row
        for row in (await db.scalars(select(EmailTemplate))).all()
    }
    created_any = False
    for key, spec in DEFAULT_TEMPLATES.items():
        if key not in existing:
            tpl = EmailTemplate(
                template_key=key,
                name=spec["name"],
                description=spec["description"],
                subject=spec["subject"],
                html_body=spec["html_body"],
                text_body=spec["text_body"],
                required_placeholders=list(spec["required_placeholders"]),
                version=1,
                is_active=True,
                updated_at=utcnow(),
                created_at=utcnow(),
            )
            db.add(tpl)
            existing[key] = tpl
            created_any = True
    if created_any:
        await db.flush()
    return sorted(existing.values(), key=lambda t: t.template_key)


def _render_string(template_str: str, variables: dict[str, Any], *, escape_html: bool) -> str:
    rendered = template_str
    for k, v in variables.items():
        val = str(v if v is not None else "")
        safe_val = html.escape(val) if escape_html else val
        rendered = rendered.replace(f"{{{{{k}}}}}", safe_val)
    return rendered


async def render_template(
    db: AsyncSession | None,
    template_key: str,
    variables: dict[str, Any],
    *,
    website_url: str = "https://shanaya.quietchat.in",
) -> tuple[str, str, str]:
    """Return (subject, html_body, text_body) for a template key."""
    merged_vars = {"website_url": website_url.rstrip("/"), **variables}
    spec: dict[str, Any] | None = DEFAULT_TEMPLATES.get(template_key)
    if db is not None:
        row = await db.scalar(select(EmailTemplate).where(EmailTemplate.template_key == template_key))
        if row is not None and row.is_active:
            spec = {
                "subject": row.subject,
                "html_body": row.html_body,
                "text_body": row.text_body,
            }
    if spec is None:
        raise ApiError(404, "template_not_found", f"Email template '{template_key}' not found.")

    subject = _render_string(spec["subject"], merged_vars, escape_html=False)
    html_body = sanitize_template_html(_render_string(spec["html_body"], merged_vars, escape_html=True))
    text_body = _render_string(spec["text_body"], merged_vars, escape_html=False)
    return subject, html_body, text_body


async def update_template(
    db: AsyncSession,
    template_key: str,
    *,
    subject: str,
    html_body: str,
    text_body: str,
    admin_id: UUID | None,
) -> EmailTemplate:
    await ensure_default_templates(db)
    row = await db.scalar(select(EmailTemplate).where(EmailTemplate.template_key == template_key).with_for_update())
    if row is None:
        raise ApiError(404, "template_not_found", f"Email template '{template_key}' not found.")

    required = list(row.required_placeholders or [])
    for ph in required:
        if ph not in html_body or ph not in text_body:
            raise ApiError(
                422,
                "missing_template_placeholder",
                f"Mandatory placeholder {ph} must remain in both HTML and plain-text templates.",
            )

    clean_html = sanitize_template_html(html_body)
    # Save previous version snapshot before updating
    db.add(
        EmailTemplateVersion(
            template_id=row.id,
            template_key=row.template_key,
            version=row.version,
            subject=row.subject,
            html_body=row.html_body,
            text_body=row.text_body,
            edited_by_admin_id=admin_id,
            created_at=utcnow(),
        )
    )
    row.subject = subject.strip()[:255]
    row.html_body = clean_html
    row.text_body = text_body
    row.version += 1
    row.updated_by_admin_id = admin_id
    row.updated_at = utcnow()
    await db.flush()
    return row


async def restore_default_template(
    db: AsyncSession,
    template_key: str,
    *,
    admin_id: UUID | None,
) -> EmailTemplate:
    default_spec = DEFAULT_TEMPLATES.get(template_key)
    if default_spec is None:
        raise ApiError(404, "template_not_found", f"Default template '{template_key}' not found.")
    return await update_template(
        db,
        template_key,
        subject=default_spec["subject"],
        html_body=default_spec["html_body"],
        text_body=default_spec["text_body"],
        admin_id=admin_id,
    )
