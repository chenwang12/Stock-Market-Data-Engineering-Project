"""Send alert emails. Another channel, such as Slack, would replace `send_alert` only."""

import os
import smtplib
from email.message import EmailMessage

SETTINGS = ("ALERT_EMAIL_FROM", "ALERT_EMAIL_APP_PASSWORD", "ALERT_EMAIL_TO")


def send_alert(subject: str, body: str) -> bool:
    """Email the alert. Returns False, and says so in the log, if email is not set up."""
    sender, password, recipient = (os.environ.get(name, "").strip() for name in SETTINGS)
    if not (sender and password and recipient):
        print(f"ALERT NOT EMAILED, set {', '.join(SETTINGS)} in .env\n{subject}\n{body}")
        return False

    message = EmailMessage()
    message["From"], message["To"] = sender, recipient
    message["Subject"] = f"[Market Tracker] {subject}"
    message.set_content(body)

    host = os.environ.get("ALERT_SMTP_HOST") or "smtp.gmail.com"
    with smtplib.SMTP_SSL(host, 465, timeout=30) as server:
        # Google shows app passwords in groups of four; the spaces are not part of them.
        server.login(sender, password.replace(" ", ""))
        server.send_message(message)
    print(f"Alert emailed: {subject}")
    return True


def alert_task_failed(context: dict) -> None:
    """Airflow calls this once, after a task has used up its retries."""
    task = context["task_instance"]
    if task.dag_id == "morning_recovery":
        next_step = (
            "There are no more automatic attempts for this batch. Each later batch covers the\n"
            "last 10 trading days, so these prices arrive with the next one that completes."
        )
    else:
        next_step = "The 8:00 AM ET run will try again for anything still missing."
    send_alert(
        f"{task.dag_id} failed",
        f"Task: {task.task_id}. Attempts: {task.try_number}.\n\n"
        f"{context.get('exception')}\n\n"
        f"{next_step}\n"
        "To try sooner, clear the failed task in Airflow: http://localhost:8080",
    )


if __name__ == "__main__":
    if not send_alert("Test", "Alert emails are working."):
        raise SystemExit(1)
