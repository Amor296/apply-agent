"""Daily run: find new internships in Egypt or remote, read and score them, email the results.

    python -m apply_agent.daily            # normal run (used by the scheduled task)
    python -m apply_agent.daily --dry      # no email, print instead

State lives in out/seen.json (git-ignored), so each posting is reported once.
"""
from __future__ import annotations

import html as H
import json
import os
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

from .matcher import location_ok, match
from .notify import send
from .profile import load
from .sources import all_jobs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
JUNIOR = re.compile(r"\b(intern|internship|trainee|training|graduate|grad|junior|jr|entry|fresh|student|early career)\b", re.I)
FIELD = re.compile(r"(data|machine learning|\bml\b|\bai\b|artificial|software|developer|engineer|python|backend|back-end|full.?stack|analyst|research|nlp|vision|llm)", re.I)


def env():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines() if (ROOT / ".env").exists() else []:
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def page_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 apply-agent"})
    with urllib.request.urlopen(req, timeout=30) as r:
        h = r.read().decode("utf-8", "replace")
    h = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", "", h)
    h = re.sub(r"<li[^>]*>", "\n- ", h)
    h = re.sub(r"<(br|/p|/h\d|/li|/div)[^>]*>", "\n", h)
    t = H.unescape(re.sub(r"<[^>]+>", "", h))
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t\xa0]+", " ", t)).strip()[:15000]


def wait_online(tries: int = 20, pause: int = 30, sleep=None) -> bool:
    """After the laptop wakes, the network can take a minute: wait up to ~10 minutes for it."""
    import time
    sleep = sleep or time.sleep
    for i in range(tries):
        try:
            urllib.request.urlopen("https://www.google.com/generate_204", timeout=10).close()
            return True
        except Exception:
            if i < tries - 1:
                sleep(pause)
    return False


def fetch_jobs(get=None, tries: int = 3, pause: int = 60, sleep=None, usual: int | None = None) -> list[dict]:
    """Fetch again if fewer than half the usual boards answered (a network blip), keep the fullest result."""
    import time
    get, sleep = get or all_jobs, sleep or time.sleep
    mark = OUT / "boards.txt"
    if usual is None:
        usual = int(mark.read_text()) if mark.exists() else 0
    best: list[dict] = []
    for i in range(tries):
        jobs = get()
        if len({j["company"] for j in jobs}) > len({j["company"] for j in best}):
            best = jobs
        if len({j["company"] for j in best}) * 2 >= usual:
            break
        if i < tries - 1:
            sleep(pause)
    n = len({j["company"] for j in best})
    if usual is not None and n * 2 >= usual and OUT.exists():
        mark.write_text(str(max(n, usual * 3 // 4)))   # follows the real count slowly
    return best


def done_today(log: Path | None = None) -> bool:
    """True once today has a run that reached the boards, so the hourly retries stop."""
    log = log or OUT / "daily.log"
    if not log.exists():
        return False
    today = str(date.today())
    return any(l.startswith(today) and " 0 boards" not in l for l in log.read_text(encoding="utf-8").splitlines())


def run(dry: bool = False) -> str:
    env()
    if not dry and done_today():
        return "already ran today"
    if not wait_online():
        return "offline, will try again next hour"
    OUT.mkdir(exist_ok=True)
    seen_file = OUT / "seen.json"
    seen = set(json.loads(seen_file.read_text())) if seen_file.exists() else set()
    profile = load(ROOT / "profile.yaml")
    jobs = fetch_jobs()
    new = [j for j in jobs if j["url"] and j["url"] not in seen]
    picks = [j for j in new if JUNIOR.search(j["title"]) and FIELD.search(j["title"])
             and location_ok(j["location"], profile.preferences.locations)]
    results = []
    from .reader import read
    for j in picks:
        try:
            posting = read(f"{j['title']}\n{j['company']} · {j['location']}\n{page_text(j['url'])}").model_dump()
            posting["location"] = posting.get("location") or j["location"]
            m = match(profile, posting)
            results.append((j, posting, m))
        except Exception as e:   # one bad page must not stop the run
            results.append((j, None, str(e)))
    seen |= {j["url"] for j in new}
    seen_file.write_text(json.dumps(sorted(seen)))
    summary = f"{date.today()}: {len(jobs)} jobs on {len({j['company'] for j in jobs})} boards, {len(new)} new, {len(picks)} fit the filter"
    try:
        from .replies import check as replies
        try:
            got = replies()
        except Exception:   # one retry after a pause, for a slow network
            import time; time.sleep(60); got = replies()
    except Exception as e:   # the inbox check must not stop the job finder
        got, summary = [], summary + f", reply check failed ({type(e).__name__})"
    if got:
        items = "".join(f"<li><b>{'BOUNCE (address does not work)' if r['bounce'] else 'Reply'}</b> from {H.escape(r['who'])} "
                        f"&lt;{H.escape(r['address'])}&gt;: {H.escape(r['subject'])}<br><i>{H.escape(r['snippet'])}</i></li>" for r in got)
        if dry or not send(f"Apply Agent: {len(got)} repl{'ies' if len(got) != 1 else 'y'} to your outreach", f"<ol>{items}</ol>"):
            print(re.sub(r"<[^>]+>", " ", items))
        summary += f", {len(got)} replies"
    if not results:
        (OUT / "daily.log").open("a", encoding="utf-8").write(summary + "\n")
        return summary
    rows = []
    for j, p, m in sorted(results, key=lambda r: -(r[2].score if p else -1)):
        if p is None:
            rows.append(f"<li><a href='{j['url']}'>{H.escape(j['title'])}</a> at {j['company']}: could not read the page ({H.escape(m)[:80]})</li>")
            continue
        status = "eligible" if m.eligible else "not eligible: " + "; ".join(m.reasons)
        rows.append(f"<li><b>{m.score}/100</b> · <a href='{j['url']}'>{H.escape(p['title'])}</a> at <b>{j['company']}</b> ({H.escape(j['location'])})<br>"
                    f"{status}. Level: {p['level']}. Missing: {H.escape(', '.join(m.missing[:6]) or 'nothing')}</li>")
    body = f"<p>{summary}.</p><ol>{''.join(rows)}</ol><p>Reply to approve an application once the CV writer (T4) and apply step (T10) are built.</p>"
    subject = f"Apply Agent: {len(results)} new internship{'s' if len(results) != 1 else ''} for you"
    if dry or not send(subject, body):
        print(subject); print(re.sub(r"<[^>]+>", " ", body))
    (OUT / "daily.log").open("a", encoding="utf-8").write(summary + f", {len(results)} reported\n")
    return summary


if __name__ == "__main__":
    print(run(dry="--dry" in sys.argv))
