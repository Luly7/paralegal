"""
tools/mailjun_tool.py
Send emails via the Mailjun API.
"""

import os
import requests


MAILJUN_API_URL = "https://api.mailjun.com/v1/messages/send"


def send_email(to_email: str, to_name: str, subject: str, html_body: str) -> dict:
    """
    Send an email through Mailjun.

    Args:
        to_email:  recipient email address
        to_name:   recipient display name
        subject:   email subject line
        html_body: HTML content of the email

    Returns:
        dict with Mailjun API response
    """
    api_key = os.getenv("MAILJUN_API_KEY")
    from_email = os.getenv("MAILJUN_FROM_EMAIL", "paralegal@yourfirm.com")
    from_name = os.getenv("MAILJUN_FROM_NAME", "Law Firm Paralegal")

    if not api_key:
        raise EnvironmentError("MAILJUN_API_KEY is not set in environment.")

    payload = {
        "from": {"email": from_email, "name": from_name},
        "to": [{"email": to_email, "name": to_name}],
        "subject": subject,
        "html": html_body,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    response = requests.post(
        MAILJUN_API_URL,
        json=payload,
        headers=headers,
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def send_client_update(
    client_email: str,
    client_name: str,
    case_name: str,
    new_status: str,
    message_body: str,
) -> dict:
    """Convenience wrapper: send a status update to the client."""
    subject = f"Update on Your Case: {case_name}"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto;">
      <h2 style="color: #2c3e50;">Case Status Update</h2>
      <p>Dear {client_name},</p>
      <p>{message_body}</p>
      <p><strong>Current Status:</strong> {new_status}</p>
      <p>If you have any questions, please don't hesitate to contact our office.</p>
      <br/>
      <p>Warm regards,<br/>Your Legal Team</p>
    </div>
    """
    return send_email(client_email, client_name, subject, html)


def send_case_manager_summary(
    manager_email: str,
    manager_name: str,
    case_name: str,
    new_status: str,
    summary: str,
) -> dict:
    """Convenience wrapper: send an internal summary to the case manager."""
    subject = f"[Case Update] {case_name} — Status: {new_status}"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto;">
      <h2 style="color: #1a252f;">Internal Case Summary</h2>
      <p>Hi {manager_name},</p>
      <p>The following case has been updated:</p>
      <table style="border-collapse:collapse; width:100%;">
        <tr>
          <td style="padding:8px; border:1px solid #ddd;"><strong>Case</strong></td>
          <td style="padding:8px; border:1px solid #ddd;">{case_name}</td>
        </tr>
        <tr>
          <td style="padding:8px; border:1px solid #ddd;"><strong>New Status</strong></td>
          <td style="padding:8px; border:1px solid #ddd;">{new_status}</td>
        </tr>
      </table>
      <h3>Agent Summary</h3>
      <p>{summary}</p>
      <p>— Paralegal AI System</p>
    </div>
    """
    return send_email(manager_email, manager_name, subject, html)
