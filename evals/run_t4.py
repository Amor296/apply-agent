"""T4: write a tailored CV for each of the 20 tuning postings (labels as input) and check it.

Local only: needs profile.yaml and GEMINI_API_KEY. CVs go to out/t4/ (git-ignored); only the numbers are reported.
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apply_agent.daily import env  # noqa: E402
from apply_agent.profile import load  # noqa: E402
from apply_agent.verify import check_cv  # noqa: E402
from apply_agent.skills import groups  # noqa: E402
from apply_agent.writer import coverage, generic, write  # noqa: E402
from apply_agent.matcher import match  # noqa: E402

env()
profile = load(ROOT / "profile.yaml")
out = ROOT / "out" / "t4"
out.mkdir(parents=True, exist_ok=True)
g = generic(profile)
rows, invented, fallbacks, gain, ceil, tail = [], 0, 0, [], [], []
for f in sorted((ROOT / "evals" / "labels").glob("*.yaml")):
    posting = yaml.safe_load(f.read_text(encoding="utf-8"))
    cache = out / f"{f.stem}.json"
    if cache.exists():
        cv, log = json.loads(cache.read_text(encoding="utf-8"))
    else:
        cv, log = write(profile, posting)
        cache.write_text(json.dumps([cv, log], ensure_ascii=False, indent=1), encoding="utf-8")
    skills = [s for gr in groups(posting["required"]) for s in gr] + posting.get("nice", [])
    final = check_cv(cv, profile, skills)
    invented += len(final)
    fallbacks += log["fallback"]
    c0, c1 = coverage(g, posting), coverage(cv, posting)
    gain.append(c1 - c0)
    m = match(profile, posting)
    ceil.append(sum(bool(r.found) for r in m.required) / len(m.required) if m.required else 1.0)
    tail.append(c1)
    rows.append(f"| {f.stem} | {posting['company']} | {log['tries']} | {'yes' if log['fallback'] else ''} | {len(final)} | {c0:.0%} | {c1:.0%} |")
    print(rows[-1], flush=True)
print(f"""
| Metric | Result | Target |
|---|---|---|
| Invented facts in final CVs | **{invented}** | 0 |
| Keyword coverage gain, tailored vs generic | **{100 * sum(gain) / len(gain):+.0f} points** | +20 |
| CVs that needed the fallback | {fallbacks}/20 | tracked |
| Coverage: generic / tailored / ceiling (what the profile can truthfully show) | {100*(sum(tail)-sum(gain))/len(gain):.0f}% / {100*sum(tail)/len(tail):.0f}% / {100*sum(ceil)/len(ceil):.0f}% | |
""")
