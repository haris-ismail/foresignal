"""Provider-agnostic email delivery.

Two backends:
  - **smtp**     : connect to `SMTP_HOST:SMTP_PORT` (Mailpit in dev, any relay
                   in prod). Zero signup, always works in the docker stack.
  - **sendgrid** : SendGrid REST API. Requires a valid `SENDGRID_API_KEY`.

`EMAIL_PROVIDER=auto` picks sendgrid when its key looks valid, else smtp.
This means the engagement-send path always has *something* to write into,
even when the SaaS key rots (which it has, repeatedly).
"""
from __future__ import annotations

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Literal

from app.core.config import settings

logger = logging.getLogger(__name__)


def _sendgrid_key_usable() -> bool:
    key = (settings.SENDGRID_API_KEY or "").strip()
    return bool(key and not key.startswith("your-"))


def resolved_provider() -> Literal["smtp", "sendgrid"]:
    """Which provider would actually be used right now."""
    cfg = (settings.EMAIL_PROVIDER or "auto").lower().strip()
    if cfg == "sendgrid":
        return "sendgrid"
    if cfg == "smtp":
        return "smtp"
    return "sendgrid" if _sendgrid_key_usable() else "smtp"


def _send_via_smtp(
    *, to_email: str, subject: str, html: str, plain: str | None = None
) -> bool:
    msg = MIMEMultipart("alternative")
    msg["From"] = f"{settings.SENDGRID_FROM_NAME} <{settings.SENDGRID_FROM_EMAIL}>"
    msg["To"] = to_email
    msg["Subject"] = subject

    if plain:
        msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as client:
            if settings.SMTP_USE_TLS:
                client.starttls()
            if settings.SMTP_USERNAME:
                client.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            client.sendmail(settings.SENDGRID_FROM_EMAIL, [to_email], msg.as_string())
        logger.info(
            "SMTP email sent to %s via %s:%s",
            to_email, settings.SMTP_HOST, settings.SMTP_PORT,
        )
        return True
    except Exception as exc:
        logger.warning(
            "SMTP send failed (%s:%s -> %s): %s",
            settings.SMTP_HOST, settings.SMTP_PORT, to_email, exc,
        )
        return False


def _send_via_sendgrid(
    *, to_email: str, subject: str, html: str
) -> bool:
    if not _sendgrid_key_usable():
        return False
    try:
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Content, Email, Mail, To

        client = SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
        message = Mail(
            from_email=Email(settings.SENDGRID_FROM_EMAIL, settings.SENDGRID_FROM_NAME),
            to_emails=To(to_email),
            subject=subject,
            html_content=Content("text/html", html),
        )
        response = client.send(message)
        accepted = 200 <= response.status_code < 300
        if not accepted:
            logger.warning("SendGrid status %s for %s", response.status_code, to_email)
        return accepted
    except Exception as exc:
        logger.warning("SendGrid send failed for %s: %s", to_email, exc)
        return False


def send_email(
    *, to_email: str, subject: str, html: str, plain: str | None = None
) -> bool:
    """Deliver an email through the resolved provider.

    Returns True if the provider accepted the message. SMTP is the safe
    fallback when SendGrid is unconfigured / rate-limited / unauthorized;
    callers don't need to know which path was used.
    """
    provider = resolved_provider()
    if provider == "sendgrid":
        ok = _send_via_sendgrid(to_email=to_email, subject=subject, html=html)
        if ok:
            return True
        # Auto mode: fall back to SMTP when SendGrid rejects (key rot, scope, etc.)
        if (settings.EMAIL_PROVIDER or "auto").lower() == "auto":
            logger.info("SendGrid failed; falling back to SMTP")
            return _send_via_smtp(to_email=to_email, subject=subject, html=html, plain=plain)
        return False
    return _send_via_smtp(to_email=to_email, subject=subject, html=html, plain=plain)
