from types import SimpleNamespace

from market_tracker import alerts


class FakeSMTP:
    sent = []

    def __init__(self, host, port, timeout):
        self.host = host

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def login(self, user, password):
        self.password = password

    def send_message(self, message):
        self.sent.append((self.host, self.password, message))


def test_failure_email(monkeypatch):
    monkeypatch.setattr(alerts.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setenv("ALERT_EMAIL_FROM", "me@example.com")
    monkeypatch.setenv("ALERT_EMAIL_APP_PASSWORD", "abcd efgh")
    monkeypatch.setenv("ALERT_EMAIL_TO", "me@example.com")
    FakeSMTP.sent.clear()
    task = SimpleNamespace(dag_id="daily_batch", task_id="fetch_snapshots", try_number=5)
    alerts.alert_task_failed({"task_instance": task, "exception": "MSFT: HTTP 500"})

    [(host, password, message)] = FakeSMTP.sent
    assert (host, password) == ("smtp.gmail.com", "abcdefgh")
    assert message["Subject"] == "[Market Tracker] daily_batch failed"
    assert "MSFT: HTTP 500" in message.get_content()
    assert "abcd" not in message.as_string()


def test_missing_settings_are_logged_without_failing(monkeypatch, capsys):
    for name in alerts.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    assert alerts.send_alert("subject", "body") is False
    assert "ALERT NOT EMAILED" in capsys.readouterr().out
