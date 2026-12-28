#!/usr/bin/env python3
"""Makes one login for the design dashboard and writes the sign-in steps to a text file on the Desktop.
Use:  LOGIN_EMAIL=name@company.com python3 make_login.py Name
No email is sent. The person sets up the phone code and their own password at the first sign-in."""
import json, os, secrets, sys, urllib.error, urllib.request
from pathlib import Path

REF = "cimqiogovonszykeynqy"
PAGE = "https://linus-labs.github.io/design-ops-dashboard/"


def call(url, method="GET", body=None, headers=None):
    q = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Content-Type": "application/json", "User-Agent": "curl/8", **(headers or {})})
    try:
        with urllib.request.urlopen(q, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"Not made. The server said {e.code}: {e.read()[:200].decode()}")


name, mail = sys.argv[1], os.environ["LOGIN_EMAIL"].strip().lower()
admin_key = (Path.home() / ".config/spock-trello-addon/sb-token").read_text().strip()
keys = call(f"https://api.supabase.com/v1/projects/{REF}/api-keys?reveal=true", headers={"Authorization": "Bearer " + admin_key})
key = next(k["api_key"] for k in keys if k["name"] == "service_role")
password = secrets.token_urlsafe(12)
call(f"https://{REF}.supabase.co/auth/v1/admin/users", "POST",
     {"email": mail, "password": password, "email_confirm": True, "user_metadata": {"must_change_pw": True}},
     {"apikey": key, "Authorization": "Bearer " + key})
out = Path.home() / "Desktop" / f"design-dashboard-login-{name.lower()}.txt"
out.touch(mode=0o600)
out.write_text(f"""Hi {name}, the design dashboard is live. It shows the Trello board and updates every 30 seconds.

1. Open {PAGE}
2. Email: {mail}
3. One-time password: {password}
4. The page shows a QR code. Scan it with Google Authenticator or Microsoft Authenticator on your phone, then type the 6 numbers.
5. Pick your own password (at least 10 characters).
""")
print("Login made. Steps are in", out)
