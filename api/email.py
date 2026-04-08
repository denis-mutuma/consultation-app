"""Optional email via SendGrid (https://sendgrid.com) — stdlib HTTP only.

Set in `.env` (API already loads it):
  SENDGRID_API_KEY — if unset, email is skipped
  EMAIL_FROM       — verified sender, e.g. "Consultation App <you@yourdomain.com>" or "you@yourdomain.com"

The recipient is the logged-in user’s email from the Clerk JWT (see `recipient_email_from_clerk_claims`).
Clerk does not put email in the token by default — in Clerk Dashboard: Configure → Sessions →
Customize session token → add a claim named `email` with value `{{user.primary_email_address}}`
(or set CLERK_EMAIL_CLAIM to match your claim name).

Optional: CLERK_EMAIL_CLAIM — JWT claim key to read (default: `email`).

If the token has no usable email, email is skipped (consultation still saves).
"""

from __future__ import annotations

import html
import json
import logging
import os
import re
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

_FROM_RE = re.compile(r"^(?P<name>.+?)\s*<(?P<email>[^>]+)>\s*$")


def _parse_from(addr: str) -> tuple[str, str | None]:
    """Return (email, optional display name)."""
    s = addr.strip()
    m = _FROM_RE.match(s)
    if m:
        name = m.group("name").strip().strip('"').strip("'")
        return m.group("email").strip(), name or None
    return s, None


def recipient_email_from_clerk_claims(decoded: dict | None) -> str | None:
    """Primary email for SendGrid `to`, from verified Clerk session claims."""
    if not decoded:
        return None
    primary = (os.getenv("CLERK_EMAIL_CLAIM") or "email").strip() or "email"
    keys: list[str] = []
    for k in (primary, "email", "primary_email_address"):
        if k and k not in keys:
            keys.append(k)
    for key in keys:
        v = decoded.get(key)
        if isinstance(v, str) and "@" in v:
            return v.strip()
    return None


def maybe_send_consultation_saved(
    *,
    patient_name: str,
    date_of_visit: str,
    output_markdown: str,
    to_email: str | None,
) -> None:
    api_key = (os.getenv("SENDGRID_API_KEY") or "").strip()
    if not api_key:
        return

    from_raw = (os.getenv("EMAIL_FROM") or "").strip()
    if not from_raw:
        logger.warning("SENDGRID_API_KEY is set but EMAIL_FROM is empty; skipping email")
        return

    recipient = (to_email or "").strip()
    if not recipient:
        logger.warning(
            "SendGrid: no recipient email in Clerk session token; "
            "add an `email` claim to the session token (see api/email.py docstring); skipping email"
        )
        return

    from_email, from_name = _parse_from(from_raw)

    subject = f"Consultation summary: {patient_name} ({date_of_visit})"
    text_body = f"{subject}\n\n---\n\n{output_markdown}"
    safe_md = html.escape(output_markdown)
    html_body = f"""<!DOCTYPE html>
<html><body>
<p><strong>{html.escape(subject)}</strong></p>
<pre style="white-space:pre-wrap;font-family:system-ui,sans-serif;font-size:14px">{safe_md}</pre>
</body></html>"""

    from_obj: dict[str, str] = {"email": from_email}
    if from_name:
        from_obj["name"] = from_name

    payload = {
        "personalizations": [
            {
                "to": [{"email": recipient}],
                "subject": subject,
            }
        ],
        "from": from_obj,
        "content": [
            {"type": "text/plain", "value": text_body},
            {"type": "text/html", "value": html_body},
        ],
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "https://api.sendgrid.com/v3/mail/send",
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        logger.warning("SendGrid email failed: %s %s", e.code, body)
    except OSError as e:
        logger.warning("SendGrid email failed: %s", e)
