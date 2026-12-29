from datetime import datetime
from html import escape
from pathlib import Path
from string import Template


def render(rows, mode):
    passed = sum(not r["errors"] for r in rows)
    items = []
    for row in rows:
        ok = not row["errors"]
        badge = "PASS" if ok else "FAIL"
        detail = "<br>".join(map(escape, row["errors"]))
        items.append(f'<li class="{badge}"><code>{row["group"].upper()}</code>'
                     f'<div>{escape(row["name"])}<small>{detail}</small></div>'
                     f'<time>{row["ms"]:.2f} ms</time><b>{badge}</b></li>')
    return Template(Path(__file__).with_name("report.html").read_text(encoding="utf8")).substitute(
        rows="".join(items), mode=mode, date=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
        count=len(rows), passed=passed, failed=len(rows)-passed, percent=round(100*passed/len(rows), 2))
