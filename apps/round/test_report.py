# python3 apps/round/test_report.py : no network
import report as r
def fake(open_issues):
    log = []
    def call(m, p, d=None): log.append((m, p.split("?")[0], d)); return open_issues if m == "GET" else {}
    return call, log
good = r.parse(0, "All well: 9 sites.\nKnown: a.yml (why); b (why)\n", "")
assert good["ok"] and good["faults"] == [] and good["known"] == ["a.yml (why)", "b (why)"]
bad = r.parse(1, "Site x answers 500\nNot checked: the open warnings\nKnown: a (why)\n", "")
assert not bad["ok"] and bad["faults"] == ["Site x answers 500"] and bad["not_checked"]
assert "broke off: KeyError" in r.parse(1, "", "Traceback\nKeyError: 'x'")["faults"][0]
c, log = fake([]); assert r.tell(good, c) == "nothing to tell" and len(log) == 1
c, log = fake([]); assert r.tell(bad, c) == "opened" and log[1][2]["assignees"] == [r.OWNER]
same = {"title": r.TITLE, "number": 7, "body": r.text(bad)}
c, log = fake([same]); assert r.tell(bad, c) == "already told" and len(log) == 1
c, log = fake([dict(same, body="old")]); assert r.tell(bad, c) == "told the change" and len(log) == 3
c, log = fake([same, {"title": "other", "number": 8, "body": ""}]); assert r.tell(good, c) == "closed" and [l[1] for l in log[1:]] == ["issues/7"]
print("ok")
