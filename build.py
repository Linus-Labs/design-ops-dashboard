#!/usr/bin/env python3
"""Builds docs/index.html: the design team's page, the sign-in, and the rule that lets only our own code run.
Run again after any change to page-from-design-team.html, gate.html or gate.js. Do not edit docs/index.html by hand."""
import base64, hashlib, sys
from pathlib import Path
from server import CHANGES, CSS

HERE = Path(__file__).resolve().parent
URL = "https://cimqiogovonszykeynqy.supabase.co"
KEY = "sb_publishable_5SyEo7ymMBnh_N49jAtoRg_aErnZGZ4"  # made to be public; it opens nothing without a sign-in
SITE = "https://linus-labs.github.io/design-ops-dashboard/"  # only this one library file may run, not the whole address
LIB = "8596965fe918e656600a1b568d3a168f5c0d3d22a600886bb6f44a6555db01e7"
LIB_SEAL = "sha384-0w2KAL2YHP6wKOkUDzkCDGgVvfmHnj02DHeQ6XcHOgTfFsGyonKOpShMH1x6nk9o"
CORNER = ('s.default.createElement("div",null,window.TEAM.board,s.default.createElement("p",null,"Trello board"),'
          's.default.createElement("div",{className:"account"},s.default.createElement("button",{onClick:window.account.change},"Change password"),'
          's.default.createElement("button",{onClick:window.account.out},"Sign out")))')
ONLINE = [
    ('<script>(()=>{var mg=', '<script>window.startDash=()=>{var mg='),
    ('l0();})();', 'l0();};'),
    ('let I=await fetch("/api/cards",{cache:"no-store"});if(!I.ok)throw Error();let Z=await I.json();', 'let Z=await window.readCards();'),
]


def seal(text):
    return "'sha384-" + base64.b64encode(hashlib.sha384(text.encode()).digest()).decode() + "'"


def build(site=SITE, out="docs/index.html"):
    if hashlib.sha256((HERE / "docs/vendor/supabase.js").read_bytes()).hexdigest() != LIB:
        raise SystemExit("The sign-in library is not the one we checked.")
    html = (HERE / "page-from-design-team.html").read_text()
    changes = [c for c in CHANGES if "Department Head" not in c[0]]
    corner = next(c[0] for c in CHANGES if "Department Head" in c[0])
    for old, new in changes + ONLINE + [(corner, CORNER)]:
        if html.count(old) != 1:
            raise SystemExit(f"This part was not found once: {old[:60]}")
        html = html.replace(old, new)
    at = html.index("<script>window.startDash="); end = html.index("</script>", at)
    app = html[at + 8:end]
    gate = (HERE / "gate.js").read_text().replace("__URL__", URL).replace("__KEY__", KEY).replace("__STORE__", "sb-" + URL[8:].split(".")[0])
    rule = (f"default-src 'none'; script-src {site}vendor/supabase.js {seal(app)} {seal(gate)}; style-src 'unsafe-inline'; img-src 'self' data:; "
            f"font-src data:; connect-src {URL}; base-uri 'none'; form-action 'none'")
    html = html[:end + 9] + (HERE / "gate.html").read_text().split("</style>\n", 1)[1] + \
        f'<script src="{site}vendor/supabase.js" integrity="{LIB_SEAL}" crossorigin="anonymous"></script><script>{gate}</script>' + html[end + 9:]
    style = (HERE / "gate.html").read_text().split("</style>\n", 1)[0] + "</style>"
    html = html.replace('<div id="root">', CSS + style + '<div id="root">', 1)
    html = html.replace('<meta charset="utf-8">', f'<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{rule}"><meta name="robots" content="noindex">', 1)
    (HERE / out).write_text(html)
    print("Built", len(html))


if __name__ == "__main__":
    build(*sys.argv[1:])  # for a test: build.py http://127.0.0.1:8799/ /some/folder/index.html
