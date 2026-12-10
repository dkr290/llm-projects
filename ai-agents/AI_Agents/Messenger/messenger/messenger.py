import os
import smtplib
from email.message import EmailMessage

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

PUSHOVER_URL = "https://api.pushover.net/1/messages.json"


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"{name} is missing in .env file.")
    return value


def send_email(subject: str, text_body: str, html_body: str) -> None:
    email_address = _require_env("EMAIL_ADDRESS")
    smtp_server = _require_env("EMAIL_SMTP_SERVER")
    app_password = _require_env("EMAIL_APP_PASSWORD")
    recipient = os.getenv("EMAIL_TO", email_address)
    smtp_port = int(os.getenv("EMAIL_SMTP_PORT", "587"))

    msg = EmailMessage()
    msg["From"] = email_address
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    with smtplib.SMTP(smtp_server, smtp_port, timeout=30) as server:
        server.starttls()
        server.login(email_address, app_password)
        server.send_message(msg)


def push(message: str) -> None:
    pushover_user = _require_env("PUSHOVER_USER")
    pushover_token = _require_env("PUSHOVER_TOKEN")

    print(f"Push: {message}")
    payload = {"user": pushover_user, "token": pushover_token, "message": message}
    response = requests.post(PUSHOVER_URL, data=payload, timeout=15)
    response.raise_for_status()
