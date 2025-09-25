"""
This file contains the utility function to send a confirmation email to the user after the call.
"""
import os
import smtplib
from dotenv import load_dotenv
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


DEFAULT_RECIPIENT_EMAILS = [
            'lindaliu0718@yahoo.com']


def send_email(physician: str, time: str, recipient_emails: list=None):
    smtp_server = "smtp.gmail.com"
    smtp_port = 587
    sender_email = "yuanlinlindaliu@gmail.com"
    load_dotenv("development.env")
    app_password = os.getenv("EMAIL_APP_PASSWORD")

    # Recipient and message
    subject = "Your appointment at Harriet Health Clinic is confirmed"
    html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; color: #333;">
            <h2 style="color:#2E86C1;">Appointment Confirmation</h2>
            <p>Hi,</p>
            <p>Your appointment at Harriet Health Clinic is <b>confirmed</b> for:</p>
            <p>
            <strong>Time:</strong> {time}<br>
            <strong>Provider:</strong> Dr. {physician}
            </p>
            <p>Thank you for booking with us!</p>
            <hr>
            <p style="font-size:12px; color:gray;">This is an automated message. Please do not reply. If you would like to schedule another appointment, please call +1 415-688-2454.</p>
        </body>
        </html>
        """

    # send email to each recipient in the list
    for email in recipient_emails:
        msg = MIMEMultipart("alternative")
        msg["From"] = sender_email
        msg["To"] = email
        msg["Subject"] = subject
        msg.attach(MIMEText(html_body, "html"))

        # Send the email
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(sender_email, app_password)
            server.send_message(msg)

        print(f"Appointment confirmation email sent to {email} successfully!")