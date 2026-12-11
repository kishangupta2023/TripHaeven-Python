import asyncio
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.core.config import get_settings


def _send_smtp_sync(to_email: str, subject: str, html_body: str) -> None:
    settings = get_settings()
    if not settings.smtp_user or not settings.smtp_pass or not settings.sender_email:
        return

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.sender_email
    msg["To"] = to_email
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_pass)
        server.sendmail(settings.sender_email, [to_email], msg.as_string())


async def send_booking_confirmation_email(
    to_email: str,
    username: str,
    booking_id: str,
    hotel_name: str,
    hotel_address: str,
    check_in_str: str,
    total_price: float,
) -> None:
    """Send booking confirmation email via Brevo SMTP."""
    settings = get_settings()
    html_body = f"""
        <h2>Your Booking Details</h2>
        <p>Dear {username},</p>
        <p>Thank you for your booking! Here are your details:</p>
        <ul>
          <li><strong>Booking ID:</strong> {booking_id}</li>
          <li><strong>Hotel Name:</strong> {hotel_name}</li>
          <li><strong>Location:</strong> {hotel_address}</li>
          <li><strong>Date:</strong> {check_in_str}</li>
          <li><strong>Booking Amount:</strong> {settings.currency} {total_price} /night</li>
        </ul>
        <p>We look forward to welcoming you!</p>
        <p>If you need to make any changes, feel free to contact us.</p>
    """
    await asyncio.to_thread(_send_smtp_sync, to_email, "Hotel Booking Details", html_body)
