import unittest, server as s
CFG = {"board": "x", "leave_out_people": ["boss"], "finished_lists": ["Completed"], "recurring_lists": ["Recurring Tasks"], "health_from_list": {"Pending/KIV": "Paused"}}
def card(name, lst, **k):
    return {"id": name, "name": name, "desc": "", "idList": lst, "idMembers": [], "labels": [], "start": None, "due": None,
            "dueComplete": False, "dateLastActivity": "2026-12-23T09:00:00.000Z", "shortUrl": "https://trello.com/c/x", **k}
def board(cs, checks=()):
    return {"name": "T", "cards": cs, "checklists": list(checks),
            "lists": [{"id": n, "name": n, "closed": n == "Old"} for n in ("Doing", "Completed", "Recurring Tasks", "Pending/KIV", "Old")],
            "members": [{"id": "b", "fullName": "The Boss", "username": "boss"}, {"id": "z", "fullName": "Zed Tan", "username": "z"}, {"id": "a", "fullName": "Amy", "username": "a"}]}
class T(unittest.TestCase):
    def names(self, r): return [x["name"] for x in r["labels"]]
    def test_finished_left_out(self):
        r = s.cards(board([card("1", "Doing"), card("2", "Completed"), card("3", "Doing", dueComplete=True), card("4", "Old")]), CFG)
        self.assertEqual([x["name"] for x in r], ["1"])
    def test_owner(self):
        r = s.cards(board([card("1", "Doing", idMembers=["b", "z"]), card("2", "Doing", idMembers=["b"])]), CFG)
        self.assertEqual([x["owner"] for x in r], ["z", None])
    def test_health(self):
        r = s.cards(board([card("1", "Pending/KIV"), card("2", "Pending/KIV", labels=[{"name": "At Risk"}]), card("3", "Recurring Tasks"), card("4", "Doing")]), CFG)
        self.assertEqual([self.names(x) for x in r], [["Paused"], ["At Risk"], [s.BAU], []])
    def test_reviews(self):
        item = lambda n: {"id": n, "name": n, "state": "incomplete"}
        r = s.reviews([{"id": "c", "name": "Checklist", "checkItems": [item("29 Dec - Test"), item("5 Jan 2027 - Next"), item("Research"), item("1080 x 1350_Template")]},
                       {"id": "d", "name": "18 Dec | Internal Review", "checkItems": [item("2 Dec - no")]}])
        self.assertEqual([x["name"] for x in r], ["29 Dec | Test", "5 Jan 2027 | Next", "18 Dec | Internal Review"])
    def test_blocker(self):
        r = s.cards(board([card("1", "Doing", desc="Hi\n**Blocker:** logo pack")]), CFG)
        self.assertEqual(r[0]["note"], "logo pack")
        r = s.cards(board([card("1", "Doing", desc="Blocker:\nNext step: send files"), card("2", "Gone")]), CFG)
        self.assertEqual([(x["note"], x["stageName"]) for x in r], [("", "Doing"), ("", "Unknown list")])
    def test_page(self):
        h = s.page(board([]) | {"name": "</script>"}, CFG)
        self.assertIn('"ids": ["a", "z"], "names": ["Amy", "Zed Tan"], "initials": ["AM", "ZT"], "board": "\\u003c/script>"', h)
if __name__ == "__main__": unittest.main()
