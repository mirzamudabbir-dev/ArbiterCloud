import asyncio
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from functools import partial

import structlog

from app.config import Settings

log = structlog.get_logger()

_SMTP_HOST = "smtp.gmail.com"
_SMTP_PORT = 587


def _send_sync(
    from_addr: str,
    app_password: str,
    to_addr: str,
    subject: str,
    body_text: str,
    body_html: str,
) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Arbiter Systems <{from_addr}>"
    msg["To"] = to_addr
    msg.attach(MIMEText(body_text, "plain"))
    msg.attach(MIMEText(body_html, "html"))

    ctx = ssl.create_default_context()
    with smtplib.SMTP(_SMTP_HOST, _SMTP_PORT) as server:
        server.ehlo()
        server.starttls(context=ctx)
        server.login(from_addr, app_password)
        server.sendmail(from_addr, to_addr, msg.as_string())


async def _send_async(
    to_addr: str,
    subject: str,
    body_text: str,
    body_html: str,
) -> None:
    settings = Settings()
    if not settings.gmail_app_password:
        log.warning("email.skipped", reason="GMAIL_APP_PASSWORD not set", to=to_addr)
        return
    fn = partial(
        _send_sync,
        settings.gmail_from,
        settings.gmail_app_password,
        to_addr,
        subject,
        body_text,
        body_html,
    )
    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(None, fn)
        log.info("email.sent", to=to_addr, subject=subject)
    except Exception as exc:
        log.error("email.failed", to=to_addr, subject=subject, error=str(exc))


def send_waitlist_notification(email: str) -> None:
    """Fire-and-forget: notify admin of a new waitlist signup."""
    settings = Settings()
    subject = f"New waitlist signup — {email}"
    text = (
        f"New waitlist entry\n\nEmail: {email}\n\n"
        f"Review it in the admin panel:\n{settings.app_base_url}/admin/waitlist"
    )
    html = f"""
<div style="font-family:'Courier New',monospace;background:#070908;color:#b6bdb7;
padding:32px;max-width:520px">
  <p style="font-size:10px;letter-spacing:0.1em;color:#6b736d;text-transform:uppercase;
    margin-bottom:24px">
    [ arbiter · systems ]
  </p>
  <p style="font-size:14px;color:#e8eae8;margin-bottom:8px">New waitlist signup</p>
  <p style="font-size:13px;color:#7cffb2;margin-bottom:24px">{email}</p>
  <a href="{settings.app_base_url}/admin/waitlist"
     style="display:inline-block;background:#7cffb2;color:#062014;font-size:11px;
            letter-spacing:0.04em;text-transform:uppercase;padding:8px 16px;
            text-decoration:none;border-radius:4px">
    View in admin panel →
  </a>
</div>
"""
    asyncio.create_task(_send_async(settings.admin_notify_email, subject, text, html))


def send_mode_change_email(
    to_email: str,
    tenant_name: str,
    old_mode: str,
    new_mode: str,
    changed_by_email: str,
    is_self: bool,
) -> None:
    """Fire-and-forget: notify a user that their tenant operational mode has changed."""
    settings = Settings()
    is_promotion = ['shadow', 'advisory', 'gated', 'autonomous'].index(new_mode) > \
        ['shadow', 'advisory', 'gated', 'autonomous'].index(old_mode)
    direction = "promoted" if is_promotion else "demoted"
    subject = f"Your Arbiter mode has been {direction} — {new_mode}"
    if is_self:
        actor_line_text = f"Changed by: you ({changed_by_email})"
        actor_line_html = f"You ({changed_by_email}) changed the mode."
    else:
        actor_line_text = f"Changed by: {changed_by_email} (admin)"
        actor_line_html = f"An admin ({changed_by_email}) changed the mode."
    text = (
        f"Your Arbiter operational mode has been {direction}.\n\n"
        f"Tenant: {tenant_name}\n"
        f"Mode: {old_mode} → {new_mode}\n"
        f"{actor_line_text}\n\n"
        f"Questions? Reply to {settings.gmail_from}"
    )
    html = f"""
<div style="font-family:'Courier New',monospace;background:#070908;color:#b6bdb7;
padding:32px;max-width:520px">
  <p style="font-size:10px;letter-spacing:0.1em;color:#6b736d;text-transform:uppercase;
    margin-bottom:24px">
    [ arbiter · systems ]
  </p>
  <p style="font-size:14px;color:#e8eae8;margin-bottom:8px">Operational mode {direction}.</p>
  <p style="font-size:12px;color:#6b736d;margin-bottom:4px">Tenant: {tenant_name}</p>
  <p style="font-size:12px;color:#6b736d;margin-bottom:24px">
    <span style="color:#b6bdb7">{old_mode}</span>
    <span style="color:#3d433f"> → </span>
    <span style="color:#7cffb2">{new_mode}</span>
  </p>
  <p style="font-size:11px;color:#6b736d;margin-bottom:24px">{actor_line_html}</p>
  <p style="font-size:11px;color:#3d433f;margin-top:24px">
    Questions?
    <a href="mailto:{settings.gmail_from}" style="color:#6b736d">{settings.gmail_from}</a>
  </p>
</div>
"""
    asyncio.create_task(_send_async(to_email, subject, text, html))


def send_plan_change_email(
    to_email: str,
    tenant_name: str,
    old_plan: str,
    new_plan: str,
    changed_by_email: str,
    is_self: bool,
) -> None:
    """Fire-and-forget: notify a user that their tenant plan has changed."""
    settings = Settings()
    subject = f"Your Arbiter plan has been updated — {new_plan}"
    if is_self:
        actor_line_text = f"Changed by: you ({changed_by_email})"
        actor_line_html = f"You ({changed_by_email}) changed the plan."
    else:
        actor_line_text = f"Changed by: {changed_by_email} (admin)"
        actor_line_html = f"An admin ({changed_by_email}) changed the plan."
    text = (
        f"Your Arbiter plan has been updated.\n\n"
        f"Tenant: {tenant_name}\n"
        f"Plan: {old_plan} → {new_plan}\n"
        f"{actor_line_text}\n\n"
        f"Questions? Reply to {settings.gmail_from}"
    )
    html = f"""
<div style="font-family:'Courier New',monospace;background:#070908;color:#b6bdb7;
padding:32px;max-width:520px">
  <p style="font-size:10px;letter-spacing:0.1em;color:#6b736d;text-transform:uppercase;
    margin-bottom:24px">
    [ arbiter · systems ]
  </p>
  <p style="font-size:14px;color:#e8eae8;margin-bottom:8px">Plan updated.</p>
  <p style="font-size:12px;color:#6b736d;margin-bottom:4px">Tenant: {tenant_name}</p>
  <p style="font-size:12px;color:#6b736d;margin-bottom:24px">
    <span style="color:#b6bdb7">{old_plan}</span>
    <span style="color:#3d433f"> → </span>
    <span style="color:#7cffb2">{new_plan}</span>
  </p>
  <p style="font-size:11px;color:#6b736d;margin-bottom:24px">{actor_line_html}</p>
  <p style="font-size:11px;color:#3d433f;margin-top:24px">
    Questions?
    <a href="mailto:{settings.gmail_from}" style="color:#6b736d">{settings.gmail_from}</a>
  </p>
</div>
"""
    asyncio.create_task(_send_async(to_email, subject, text, html))


def send_invite_email(to_email: str, invite_url: str) -> None:
    """Fire-and-forget: send invite link to a waitlist applicant."""
    settings = Settings()
    subject = "Your Arbiter Systems invite"
    text = (
        f"You're invited to Arbiter Systems.\n\n"
        f"Use this link to create your account (expires in 7 days):\n{invite_url}\n\n"
        f"Questions? Reply to {settings.gmail_from}"
    )
    html = f"""
<div style="font-family:'Courier New',monospace;background:#070908;color:#b6bdb7;
padding:32px;max-width:520px">
  <p style="font-size:10px;letter-spacing:0.1em;color:#6b736d;text-transform:uppercase;
    margin-bottom:24px">
    [ arbiter · systems ]
  </p>
  <p style="font-size:14px;color:#e8eae8;margin-bottom:8px">You're invited.</p>
  <p style="font-size:12px;color:#6b736d;margin-bottom:24px;line-height:1.6">
    Create your account using the link below.<br/>
    The link expires in 7 days.
  </p>
  <a href="{invite_url}"
     style="display:inline-block;background:#7cffb2;color:#062014;font-size:11px;
            letter-spacing:0.04em;text-transform:uppercase;padding:8px 16px;
            text-decoration:none;border-radius:4px">
    Create account →
  </a>
  <p style="font-size:11px;color:#3d433f;margin-top:24px">
    Questions?
    <a href="mailto:{settings.gmail_from}" style="color:#6b736d">{settings.gmail_from}</a>
  </p>
</div>
"""
    asyncio.create_task(_send_async(to_email, subject, text, html))
