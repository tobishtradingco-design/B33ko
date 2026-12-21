"""Email (SMTP/IMAP) and a local ICS calendar."""
import email
import imaplib
import os
import smtplib
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from email.header import decode_header, make_header
from .context import tool


def _ics_escape(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics_dt(value):
    """Accept ISO-8601 and return UTC basic format (YYYYMMDDTHHMMSSZ)."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def tools(ctx):
    cal_path = lambda: ctx.path(os.getenv("CALENDAR_FILE", "calendar.ics"))

    def send_email(to, subject, body):
        host = os.getenv("SMTP_HOST")
        if not host:
            return "ERROR: SMTP_HOST not configured"
        msg = EmailMessage()
        msg["From"] = os.getenv("SMTP_FROM") or os.getenv("SMTP_USER", "")
        msg["To"], msg["Subject"] = to, subject.replace("\n", " ")
        msg.set_content(body)
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=20) as s:
            s.starttls()
            if os.getenv("SMTP_USER"):
                s.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASS", ""))
            s.send_message(msg)
        return f"Email sent to {to}."

    def read_inbox(limit=5):
        host = os.getenv("IMAP_HOST")
        if not host:
            return "ERROR: IMAP_HOST not configured"
        m = imaplib.IMAP4_SSL(host, timeout=20)
        try:
            m.login(os.getenv("IMAP_USER", ""), os.getenv("IMAP_PASS", ""))
            m.select("INBOX", readonly=True)
            _, data = m.search(None, "ALL")
            ids = data[0].split()[-int(limit) :]
            out = []
            for i in reversed(ids):
                _, d = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
                h = email.message_from_bytes(d[0][1])
                out.append(
                    " | ".join(str(make_header(decode_header(h.get(k, "")))) for k in ("Date", "From", "Subject"))
                )
            return "\n".join(out) or "Inbox empty."
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def add_calendar_event(title, start, end=None, description=""):
        p = cal_path()
        if not p.exists():
            p.write_text("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//HarkOpen//EN\r\nEND:VCALENDAR\r\n")
        s = _ics_dt(start)
        e = _ics_dt(end) if end else s
        ev = [
            "BEGIN:VEVENT",
            f"UID:{uuid.uuid4()}@hark-open",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART:{s}",
            f"DTEND:{e}",
            f"SUMMARY:{_ics_escape(title)}",
        ]
        if description:
            ev.append(f"DESCRIPTION:{_ics_escape(description)}")
        ev.append("END:VEVENT")
        txt = p.read_text()
        txt = txt.replace("END:VCALENDAR", "\r\n".join(ev) + "\r\nEND:VCALENDAR")
        p.write_text(txt)
        return f"Added '{title}' at {start}."

    def list_calendar_events():
        p = cal_path()
        if not p.exists():
            return "No events."
        events, cur = [], None
        for line in p.read_text().splitlines():
            if line == "BEGIN:VEVENT":
                cur = {}
            elif line == "END:VEVENT" and cur is not None:
                events.append(cur)
                cur = None
            elif cur is not None and ":" in line:
                k, v = line.split(":", 1)
                cur[k] = v
        events.sort(key=lambda e: e.get("DTSTART", ""))
        return "\n".join(f"{e.get('DTSTART','?')} - {e.get('SUMMARY','(untitled)')}" for e in events) or "No events."

    s = {"type": "string"}
    return [
        tool(
            "send_email",
            "Send an email via SMTP. IRREVERSIBLE: requires user approval.",
            {"to": s, "subject": s, "body": s},
            ["to", "subject", "body"],
            send_email,
            needs_approval=True,
        ),
        tool("read_inbox", "Read the latest email headers via IMAP.", {"limit": {"type": "integer"}}, [], read_inbox),
        tool(
            "add_calendar_event",
            "Add an event to the local ICS calendar. Times are ISO-8601.",
            {"title": s, "start": s, "end": s, "description": s},
            ["title", "start"],
            add_calendar_event,
        ),
        tool("list_calendar_events", "List events in the local ICS calendar.", handler=list_calendar_events),
    ]
