"""Notifikasi email sederhana lewat SMTP. Tanpa SMTP_HOST, seluruh fungsi tidak melakukan apa-apa.
Kegagalan kirim hanya dicatat di log: notifikasi tidak boleh menggagalkan transaksi data."""
import logging
import smtplib
import threading
from email.message import EmailMessage

from ..config import get_settings

log = logging.getLogger("plnnr.notify")


def _deliver(msg: EmailMessage) -> None:
    s = get_settings()
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            if s.smtp_starttls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
    except Exception:  # noqa: BLE001
        log.exception("Gagal mengirim email ke %s", msg["To"])


def _dispatch(msg: EmailMessage) -> None:
    threading.Thread(target=_deliver, args=(msg,), daemon=True).start()


def send(recipients: list[str], subject: str, body: str) -> None:
    s = get_settings()
    recipients = sorted({r for r in recipients if r})
    if not s.smtp_host or not recipients:
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, ", ".join(recipients), f"[Green Portfolio] {subject}"
    msg.set_content(f"{body}\n\n{s.app_url}/approvals\n\nEmail otomatis dari PLN NR Green Portfolio.")
    _dispatch(msg)
