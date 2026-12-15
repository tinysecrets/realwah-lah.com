import html
import logging
import os
from typing import Optional

import requests

logger = logging.getLogger(__name__)


class EmailService:
    """Server-side email delivery through the Resend HTTP API."""

    def __init__(self):
        self.api_key = os.environ.get("RESEND_API_KEY", "").strip()
        self.from_email = os.environ.get("RESEND_FROM_EMAIL", "").strip()
        self.api_url = "https://api.resend.com/emails"

    def send_email(self, to_email: str, subject: str, html_content: str, text_content: Optional[str] = None) -> tuple[bool, str]:
        """Send an email through Resend without exposing credentials or tokens in logs."""
        if not self.api_key or not self.from_email:
            logger.warning("Resend email configuration is incomplete; email not sent")
            return False, "Email service not configured"

        payload = {"from": self.from_email, "to": [to_email], "subject": subject, "html": html_content, "reply_to": os.environ.get("RESEND_REPLY_TO", "support@wah-lah.com")}
        if text_content:
            payload["text"] = text_content

        try:
            response = requests.post(
                self.api_url,
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                timeout=10,
            )
        except requests.RequestException as exc:
            logger.error("Resend request failed: %s", exc)
            return False, "Email delivery failed"

        if 200 <= response.status_code < 300:
            logger.info("Email sent to %s", to_email)
            return True, "Email sent successfully"

        logger.error("Resend rejected email with HTTP %s", response.status_code)
        return False, "Email delivery failed"

    def _branded(self, heading: str, paras: list[str]) -> str:
        frontend = os.environ.get("FRONTEND_URL", "https://wah-lah.com").rstrip("/")
        safe_frontend = html.escape(frontend, quote=True)
        body = "".join(f'<p style="margin:0 0 14px;line-height:1.55;color:#f3e8ff;">{para}</p>' for para in paras)
        return (
            '<!DOCTYPE html><html><body style="margin:0;background:#1e0a23;font-family:Arial,sans-serif;">'
            '<div style="max-width:600px;margin:0 auto;padding:32px 24px;background:#1e0a23;color:#ffffff;">'
            '<div style="color:#d4af37;font-size:28px;font-weight:700;letter-spacing:2px;">WAH-LAH</div>'
            f'<h1 style="color:#d4af37;font-size:24px;margin:24px 0 16px;">{html.escape(heading)}</h1>'
            f"{body}"
            f'<p style="margin:24px 0;"><a href="{safe_frontend}" style="display:inline-block;padding:12px 20px;background:#d4af37;color:#1e0a23;font-weight:700;text-decoration:none;border-radius:6px;">Open WAH-LAH</a></p>'
            '<p style="color:#cbb8d9;font-size:13px;line-height:1.5;">Need help? Contact support at <a href="mailto:support@wah-lah.com" style="color:#d4af37;">support@wah-lah.com</a>.</p>'
            "</div></body></html>"
        )

    def send_welcome_email(self, to_email: str, name: str) -> tuple[bool, str]:
        safe_name = html.escape(name)
        frontend = os.environ.get("FRONTEND_URL", "https://wah-lah.com").rstrip("/")
        body = f"<html><body><h1>WAH-LAH</h1><h2>Welcome, {safe_name}!</h2><p><a href=\"{html.escape(frontend)}\">Start Playing</a></p></body></html>"
        return self.send_email(to_email, "Welcome to WAH-LAH", body, f"Welcome to WAH-LAH, {name}! {frontend}")

    def send_deposit_confirmation(self, to_email: str, name: str, amount: float, credits: float, game_name: str) -> tuple[bool, str]:
        safe_name = html.escape(str(name))
        safe_game = html.escape(str(game_name))
        body = self._branded(
            "Deposit Confirmed",
            [
                f"Hi {safe_name}, your deposit was credited.",
                f"Amount: <strong>${amount:.2f}</strong>",
                f"Bonus credits: <strong>{credits:.2f}</strong>",
                f"Platform: {safe_game}",
            ],
        )
        text = chr(10).join(
            [
                f"Hi {name}, your deposit of ${amount:.2f} was credited.",
                f"Bonus credits: {credits:.2f}",
                f"Platform: {game_name}",
                "Open WAH-LAH: https://wah-lah.com",
                "Support: support@wah-lah.com",
            ]
        )
        return self.send_email(to_email, f"Deposit Confirmed - ${amount:.2f} - WAH-LAH", body, text)
        

    def send_withdrawal_notification(self, to_email: str, name: str, amount: float, status: str, btc_address: Optional[str] = None) -> tuple[bool, str]:
        safe_name = html.escape(str(name))
        status_title = str(status).strip().title() or "Update"
        paras = [
            f"Hi {safe_name}, your cashout is <strong>{html.escape(status_title)}</strong>.",
            f"Amount: <strong>${amount:.2f}</strong>",
        ]
        text_lines = [f"Hi {name}, your cashout is {status_title}.", f"Amount: ${amount:.2f}"]
        if btc_address:
            paras.append(f"BTC address: {html.escape(str(btc_address))}")
            text_lines.append(f"BTC address: {btc_address}")
        body = self._branded(f"Cashout {status_title}", paras)
        text_lines.extend(["Open WAH-LAH: https://wah-lah.com", "Support: support@wah-lah.com"])
        return self.send_email(to_email, f"Cashout {status_title} - WAH-LAH", body, chr(10).join(text_lines))
        

    def send_support_ticket_ack(self, to_email: str, name: str, subject: str, ticket_id: str) -> tuple[bool, str]:
        safe_name = html.escape(str(name))
        safe_subject = html.escape(str(subject))
        safe_ticket = html.escape(str(ticket_id))
        body = self._branded(
            "Support Ticket Received",
            [
                f"Hi {safe_name}, we received your support ticket.",
                f"Subject: {safe_subject}",
                f"Ticket: {safe_ticket}",
                "Our support team will reply to this email address.",
            ],
        )
        text = chr(10).join(
            [
                f"Hi {name}, we received your support ticket.",
                f"Subject: {subject}",
                f"Ticket: {ticket_id}",
                "Our support team will reply to this email address.",
                "Open WAH-LAH: https://wah-lah.com",
                "Support: support@wah-lah.com",
            ]
        )
        return self.send_email(to_email, f"WAH-LAH Support — Ticket {ticket_id}", body, text)

    def send_support_ticket_alert(
        self, user_email: str, name: str, subject: str, message: str, priority: str, ticket_id: str
    ) -> tuple[bool, str]:
        alert_email = os.environ.get("SUPPORT_ALERT_EMAIL", "admin@wah-lah.com")
        safe_message = html.escape(str(message)).replace(chr(10), "<br>")
        body = self._branded(
            "New Support Ticket",
            [
                f"From: {html.escape(str(name))} &lt;{html.escape(str(user_email))}&gt;",
                f"Priority: {html.escape(str(priority))}",
                f"Subject: {html.escape(str(subject))}",
                f"Ticket: {html.escape(str(ticket_id))}",
                safe_message,
            ],
        )
        text = chr(10).join(
            [
                f"From: {name} <{user_email}>",
                f"Priority: {priority}",
                f"Subject: {subject}",
                f"Ticket: {ticket_id}",
                "",
                str(message),
            ]
        )
        return self.send_email(alert_email, f"[Support {priority}] {subject} — {ticket_id}", body, text)

    def send_welcome_rich(self, to_email: str, name: str) -> tuple[bool, str]:
        frontend = os.environ.get("FRONTEND_URL", "https://wah-lah.com").rstrip("/")
        safe_name = html.escape(name)
        safe_frontend = html.escape(frontend, quote=True)
        body = f"<html><body style=\"background:#1e0a23;color:#e9dfc2;padding:30px\"><h1>WAH-LAH <span style=\"color:#d4af37\">THE MAGIC REVEAL</span></h1><p>Welcome, {safe_name}! Your WAH-LAH account is ready.</p><p><a href=\"{safe_frontend}\">Begin the Reveal →</a></p><p>This message was sent from {html.escape(self.from_email)}</p></body></html>"
        return self.send_email(to_email, "Welcome to WAH-LAH — The Magic Reveal", body, f"Welcome to WAH-LAH, {name}! Visit {frontend} to get started.")

    def send_password_reset_email(self, to_email: str, name: str, token: str) -> tuple[bool, str]:
        """Send the one-time reset link. The token is never logged or returned."""
        frontend = os.environ.get("FRONTEND_URL", "https://wah-lah.com").rstrip("/")
        reset_path = os.environ.get("PASSWORD_RESET_PATH", "/reset-password")
        reset_link = f"{frontend}{reset_path}?token={token}"
        safe_name = html.escape(name)
        safe_link = html.escape(reset_link, quote=True)
        body = f"<html><body style=\"background:#2b0b2f;color:#e9dfc2;padding:28px\"><h2>Password Reset Requested</h2><p>Hi {safe_name}, we received a request to reset your password.</p><p>This link expires in 60 minutes and can only be used once.</p><p><a href=\"{safe_link}\">Reset Password</a></p><p>{safe_link}</p></body></html>"
        text = f"Reset your WAH-LAH password: {reset_link}\nThis link expires in 60 minutes."
        return self.send_email(to_email, "WAH-LAH Password Reset", body, text)


email_service = EmailService()
