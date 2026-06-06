"""Email helpers (verification, invite, alert, digest, engagement notification).

Provider-agnostic: delegates to `app.integrations.email_provider.send_email`
which routes through SMTP (Mailpit in dev, real relay in prod) or SendGrid
depending on `EMAIL_PROVIDER`.
"""
from __future__ import annotations

import logging

from app.core.config import settings
from app.integrations.email_provider import send_email

logger = logging.getLogger(__name__)


async def send_verification_email(to_email: str, token: str) -> None:
    verification_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="color: #1a1a2e;">Welcome to Foresignal!</h2>
        <p>Please verify your email address by clicking the button below:</p>
        <a href="{verification_url}"
           style="display: inline-block; padding: 12px 24px; background-color: #6c63ff;
                  color: white; text-decoration: none; border-radius: 6px; margin: 16px 0;">
            Verify Email
        </a>
        <p style="color: #666; font-size: 14px;">
            If you didn't create an account, you can safely ignore this email.
        </p>
        <p style="color: #666; font-size: 12px;">
            Or copy and paste this link: {verification_url}
        </p>
    </div>
    """
    send_email(to_email=to_email, subject="Verify your Foresignal email", html=html)


async def send_invite_email(
    to_email: str, inviter_name: str, org_name: str, token: str
) -> None:
    invite_url = f"{settings.FRONTEND_URL}/accept-invite?token={token}"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="color: #1a1a2e;">You've been invited!</h2>
        <p><strong>{inviter_name}</strong> has invited you to join
           <strong>{org_name}</strong> on Foresignal.</p>
        <a href="{invite_url}"
           style="display: inline-block; padding: 12px 24px; background-color: #6c63ff;
                  color: white; text-decoration: none; border-radius: 6px; margin: 16px 0;">
            Accept Invitation
        </a>
        <p style="color: #666; font-size: 14px;">
            If you weren't expecting this invitation, you can safely ignore this email.
        </p>
    </div>
    """
    send_email(
        to_email=to_email,
        subject=f"{inviter_name} invited you to join {org_name} on Foresignal",
        html=html,
    )


async def send_engagement_notification(
    to_email: str,
    *,
    platform: str,
    action_type: str,
    author_handle: str,
    source_url: str | None,
    content: str,
    signal_score: float | None = None,
) -> bool:
    """Email the approver the final outreach draft + the source link.

    Returns True if the chosen provider accepted the message. The engagement
    service maps this onto `delivery_status` (email_sent vs logged).
    """
    safe_content = (content or "").replace("\n", "<br/>")
    source_button = ""
    if source_url:
        source_button = (
            f'<a href="{source_url}" style="display:inline-block;padding:10px 18px;'
            f'background:#FF6A3D;color:#fff;text-decoration:none;border-radius:6px;'
            f'margin:8px 0;">Open source thread</a>'
        )
    score_line = (
        f"<p style='color:#666;font-size:13px;'>Composite score: <strong>{signal_score:.1f}</strong></p>"
        if signal_score is not None else ""
    )
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 640px; margin: 0 auto;">
        <h2 style="color: #1a1a2e;">Approved outreach is ready to post</h2>
        <p style="color:#444;">Target: <strong>@{author_handle}</strong> on <strong>{platform}</strong> &middot; action: <strong>{action_type}</strong></p>
        {score_line}
        <div style="background:#f8f8fb;border-left:4px solid #FF6A3D;padding:14px 18px;border-radius:8px;margin:14px 0;line-height:1.55;">
            {safe_content}
        </div>
        {source_button}
        <p style="color:#888;font-size:12px;margin-top:24px;">
            Foresignal keeps every send human-in-the-loop. Copy the draft above and post it on the linked thread.
        </p>
    </div>
    """
    plain = (
        f"Approved {action_type} for @{author_handle} on {platform}\n\n"
        f"{content}\n\nSource: {source_url or ''}\n"
    )
    return send_email(
        to_email=to_email,
        subject=f"Foresignal: approved {action_type} for @{author_handle} on {platform}",
        html=html,
        plain=plain,
    )


async def send_alert_email(to_email: str, signal_summary: str) -> None:
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="color: #1a1a2e;">Signal Alert</h2>
        <p>A high-score signal has been detected that matches your criteria:</p>
        <div style="background-color: #f5f5f5; padding: 16px; border-radius: 8px;
                    margin: 16px 0; border-left: 4px solid #6c63ff;">
            {signal_summary}
        </div>
        <a href="{settings.FRONTEND_URL}/signals"
           style="display: inline-block; padding: 12px 24px; background-color: #6c63ff;
                  color: white; text-decoration: none; border-radius: 6px; margin: 16px 0;">
            View in Foresignal
        </a>
    </div>
    """
    send_email(
        to_email=to_email,
        subject="Foresignal Alert: High-Score Signal Detected",
        html=html,
    )


async def send_daily_digest(to_email: str, stats: dict) -> None:
    new_signals = stats.get("new_signals", 0)
    top_score = stats.get("top_score", 0)
    total_accounts = stats.get("total_accounts", 0)
    hot_accounts = stats.get("hot_accounts", 0)
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="color: #1a1a2e;">Daily Digest</h2>
        <p>Here's your summary for today:</p>
        <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
            <tr style="border-bottom: 1px solid #eee;">
                <td style="padding: 8px 0; color: #666;">New Signals</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold;">{new_signals}</td>
            </tr>
            <tr style="border-bottom: 1px solid #eee;">
                <td style="padding: 8px 0; color: #666;">Highest Score</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold;">{top_score}</td>
            </tr>
            <tr style="border-bottom: 1px solid #eee;">
                <td style="padding: 8px 0; color: #666;">Total Accounts</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold;">{total_accounts}</td>
            </tr>
            <tr>
                <td style="padding: 8px 0; color: #666;">Hot Accounts</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold;">{hot_accounts}</td>
            </tr>
        </table>
        <a href="{settings.FRONTEND_URL}/dashboard"
           style="display: inline-block; padding: 12px 24px; background-color: #6c63ff;
                  color: white; text-decoration: none; border-radius: 6px; margin: 16px 0;">
            Open Dashboard
        </a>
    </div>
    """
    send_email(to_email=to_email, subject="Your Foresignal Daily Digest", html=html)
