#!/usr/bin/env python3
"""Design Ops dashboard: the design team's own page, fed by their Trello board.

Reads only. Every Trello call here is a GET. Runs on this Mac only (127.0.0.1).
The Trello key and token are read from $HOME/.config/spock-trello-addon/ and never reach the page.
Settings (board, list names) are in settings.json.
"""
import json, re, sys, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = Path.home() / ".config/spock-trello-addon"
PORT = 8797
HEALTH = ["On Track", "At Risk", "Delayed", "Paused", "Pending Feedback", "To Follow-up"]
BAU = "Recurring / BAU"
# "29 Dec - Test out Figma Weave" (how the team writes checklist lines) or "29 Dec | Test"
DATED = re.compile(r"(?i)^\s*(\d{1,2})\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+(\d{4}))?\s*(?:\||-|\u2013|:)\s*(\S.*)$")


def settings():
    return json.loads((HERE / "settings.json").read_text())


def read_board(board):
    q = urllib.parse.urlencode({
        "fields": "name", "lists": "all", "list_fields": "name,closed",
        "cards": "open", "card_fields": "name,desc,idList,idMembers,labels,start,due,dueComplete,dateLastActivity,shortUrl",
        "checklists": "all", "members": "all", "member_fields": "fullName,username"})
    key, token = ((KEYS / n).read_text().strip() for n in ("trello-key", "trello-token"))
    req = urllib.request.Request(
        f"https://api.trello.com/1/boards/{urllib.parse.quote(board)}?{q}",
        headers={"Authorization": f'OAuth oauth_consumer_key="{key}", oauth_token="{token}"'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def team(board, cfg):
    out = [m for m in board["members"] if m["username"] not in cfg["leave_out_people"]]
    return sorted(out, key=lambda m: m["fullName"].lower())


def initials(name):
    w = name.split()
    return ((w[0][0] + w[-1][0]) if len(w) > 1 else name[:2]).upper()


def dated(text):
    m = DATED.match(text)
    if m:
        return f"{int(m[1])} {m[2][:3].title()}{' ' + m[3] if m[3] else ''} | {m[4].strip()}"


def reviews(checklists):
    """A checklist with a date in its name counts as one review. Otherwise each dated line counts."""
    out = []
    for c in checklists:
        items = c.get("checkItems", [])
        name = dated(c["name"])
        if name:
            out.append({"id": c["id"], "name": name, "checkItems": items})
            continue
        for i in items:
            if dated(i["name"]):
                out.append({"id": i["id"], "name": dated(i["name"]), "checkItems": [i]})
    return out


def cards(board, cfg):
    lists = {l["id"]: l for l in board["lists"]}
    who = {m["id"] for m in team(board, cfg)}
    checks = {}
    for c in board["checklists"]:
        checks.setdefault(c["idCard"], []).append(c)
    out = []
    for c in board["cards"]:
        l = lists.get(c["idList"], {"name": "Unknown list", "closed": False})
        if l["closed"] or c["dueComplete"] or {l["name"], l.get("id")} & set(cfg["finished_lists"]):
            continue
        labels = [x["name"] for x in c["labels"] if x["name"]]
        if {l["name"], l.get("id")} & set(cfg["recurring_lists"]) and BAU not in labels:
            labels.append(BAU)
        health = cfg["health_from_list"].get(l.get("id")) or cfg["health_from_list"].get(l["name"])
        if health and not set(labels) & set(HEALTH):
            labels.append(health)
        blocker = re.search(r"(?im)^[ \t*_#-]*blocker[ \t*_]*:[ \t*_]*([^\s*_].*)$", c["desc"] or "")
        out.append({
            "id": len(out), "name": c["name"], "stageName": l["name"],
            "owner": next((m for m in c["idMembers"] if m in who), None),
            "labels": [{"name": n} for n in labels], "start": c["start"], "due": c["due"],
            "dateLastActivity": c["dateLastActivity"], "shortUrl": c["shortUrl"],
            "note": blocker[1].strip() if blocker else "",
            "checklists": reviews(checks.get(c["id"], []))})
    return out


# Small changes to the team's page so it can show live data. Each must match exactly once.
CHANGES = [
    ('<html lang="en-GB">', '<html lang="en-GB" data-live="true">'),
    ('var kt=["Me","Designer A","Designer B"],rg=["ME","DA","DB"]', 'var kt=window.TEAM.names,rg=window.TEAM.initials'),
    # the sample says "2 hours ago" for anything touched today
    ('e===0?"2 hours ago"', 'e<=0?"Today"'),
    # the blocker line; the owner matched by Trello id (a new team member reloads the page);
    # whether the card has its own start date; whether it carries the Client Project label
    ('id:e.id,owner:e.owner,', 'id:e.id,note:e.note,owner:own(e.owner),noStart:!e.start,client:a.includes("Client Project"),seen:xe-ra(e.dateLastActivity),'),
    ('function jI(e){', 'function own(o){let n=window.TEAM.ids.indexOf(o);return o&&n<0&&location.reload(),n}function jI(e){'),
    # the year of a date in a name: the year written there, else the year that puts it nearest the card's own
    # Trello due date, else the team's rule (30 days past means next year; "31 Dec" read on 1 January is yesterday)
    ('function ag(e,a=new Date){', 'function ag(e,a=new Date,ref=null){'),
    (r'([A-Za-z]{3,9})\s*\|\s*(.+?)\s*$/.exec(e);if(!t||!t[3].trim())', r'([A-Za-z]{3,9})(?:\s+(\d{4}))?\s*\|\s*(.+?)\s*$/.exec(e);if(!t||!t[4].trim())'),
    ('title:t[3].trim()', 'title:t[4].trim()'),
    ('let f=new Date(Gn+o*864e5).getUTCFullYear()', 'let f=t[3]?+t[3]:new Date(Gn+(ref??o)*864e5).getUTCFullYear()'),
    ('return(r-Gn)/864e5<o-30&&(f++,r=d()),', 'let lo=ref==null?o-30:ref-183,hi=ref==null?o+334:ref+183;return t[3]||((r-Gn)/864e5<lo?(f++,r=d()):(r-Gn)/864e5>hi&&(f--,r=d())),'),
    ('let t=ag(e.name,a),l=', 'let t=ag(e.name,a,e.due?ra(e.due):null),l='),
    ('let o=ag(u.name,a);', 'let o=ag(u.name,a,t?ra(t.dueAt):e.due?ra(e.due):null);'),
    # a date in another year says its year
    ('toLocaleDateString("en-GB",{timeZone:"UTC",day:"numeric",month:"short"})',
     'toLocaleDateString("en-GB",{timeZone:"UTC",day:"numeric",month:"short",...(new Date(Date.UTC(2026,11,e)).getUTCFullYear()!==new Date(Date.UTC(2026,11,xe)).getUTCFullYear()&&{year:"2-digit"})})'),
    # a card with no start date says TBD instead of repeating its deadline
    ('Pe(I.start)', 'Pe(I.noStart?null:I.start)'),
    ('Pe(D.start)', 'Pe(D.noStart?null:D.start)'),
    # only the label makes a card a client project
    ('fg=e=>e.bau?"Recurring / BAU":"Client Project"', 'fg=e=>e.bau?"Recurring / BAU":e.client?"Client Project":"Unlabelled"'),
    ('b.filter(I=>!I.bau).length+" client \\xB7 "+b.filter(I=>I.bau).length+" recurring"',
     'b.filter(I=>I.client&&!I.bau).length+" client \\xB7 "+b.filter(I=>I.bau).length+" recurring"+(b.some(I=>!I.client&&!I.bau)?" \\xB7 "+b.filter(I=>!I.client&&!I.bau).length+" unlabelled":"")'),
    # an open card shows the new data after a refresh, and closes if the card is finished
    ('a(Z.map(jI)),p(0)', 'Z=Z.map(jI),a(Z),m(q=>q&&q!=="spec"?Z.find(x=>x.url===q.url)??null:q),p(0)'),
    # days counted on the Singapore calendar
    ('og(I.age)', 'og(I.seen)'),
    ('og(D.age)', 'og(D.seen)'),
    # the week runs Monday to Sunday, as the team's own notes say
    ('d.due>=xe&&d.due<=Bd+6', 'd.due>=Bd&&d.due<=Bd+6'),
    # read Trello every 30 seconds while the page is in view, not only on Refresh (Linus, 28 Dec 2026)
    ('{ra()!==xe&&location.reload()},3e4)', '{ra()!==xe?location.reload():document.hidden||Fo()},3e4)'),
    # nobody signs in, so the corner names the board, not a person
    ('s.default.createElement(Zn,{i:0}),s.default.createElement("div",null,"Me",s.default.createElement("p",null,"Department Head"))',
     's.default.createElement("div",null,window.TEAM.board,s.default.createElement("p",null,"Trello board"))'),
]
CSS = """<style>
.stage.s-1 i{background:#64748b}.bar-1{background-color:#64748b;color:#fff}
.person3,.person6{background:#fef3c7;color:#92400e}.person4,.person7{background:#ffe4e6;color:#9f1239}.person5{background:#e2e8f0;color:#334155}
.bar3,.bar6{background-color:#b45309}.bar4,.bar7{background-color:#be123c}.bar5{background-color:#475569}
.line>.project{min-width:0;padding-right:10px}.line>.project>span:last-child{min-width:0;white-space:normal;overflow-wrap:anywhere;line-height:1.3}
td:nth-child(2){white-space:normal;min-width:130px}td:first-child .project>span:last-child{white-space:normal;max-width:210px}
</style>"""


def page(board, cfg):
    html = (HERE / "page-from-design-team.html").read_text()
    for old, new in CHANGES:
        if html.count(old) != 1:
            raise RuntimeError(f"The design team's page has changed; this part was not found once: {old[:60]}")
        html = html.replace(old, new)
    people = [m["fullName"] for m in team(board, cfg)]
    data = json.dumps({"ids": [m["id"] for m in team(board, cfg)], "names": people, "initials": [initials(p) for p in people], "board": board["name"]})
    data = data.replace("<", "\\u003c")
    return html.replace('<div id="root">', f'{CSS}<script>window.TEAM={data}</script><div id="root">', 1)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        # refuse other websites that point a name at this Mac
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            return self.reply(403, "text/plain", "Not allowed")
        if path not in ("/", "/api/cards"):
            return self.reply(404, "text/plain", "Not found")
        try:
            cfg = settings()
            board = read_board(cfg["board"])
            if path == "/":
                self.reply(200, "text/html; charset=utf-8", page(board, cfg))
            else:
                self.reply(200, "application/json", json.dumps(cards(board, cfg)))
        except (urllib.error.URLError, OSError, KeyError, ValueError, RuntimeError) as e:
            print("Error:", type(e).__name__, e, file=sys.stderr)
            self.reply(502, "text/plain; charset=utf-8", "Trello could not be read. See the window that runs the dashboard.")

    def reply(self, code, kind, body):
        body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"Design Ops dashboard: http://127.0.0.1:{PORT}  (close this window to stop it)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
