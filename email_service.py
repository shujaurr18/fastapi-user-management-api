import os
from email.message import EmailMessage
import aiosmtplib
from dotenv import load_dotenv

load_dotenv()


async def send_welcome_email(to_email: str):
    message = EmailMessage()

    message["From"] = os.getenv("SMTP_EMAIL")
    message["To"] = to_email
    message["Subject"] = "Welcome to Our App"

    message.set_content(
        "Welcome! Your account has been created successfully."
    )

    await aiosmtplib.send(
        message,
        hostname="smtp.gmail.com",
        port=587,
        start_tls=True,
        username=os.getenv("SMTP_EMAIL"),
        password=os.getenv("SMTP_PASSWORD")
    )