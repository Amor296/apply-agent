"""Run the posting reader on the 20 postings and score it against the frozen labels.

    GEMINI_API_KEY=... python evals/run_t2.py          # calls Gemini, caches answers in evals/out/t2/
    python evals/run_t2.py --cached                    # re-score the cached answers only
"""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apply_agent.skills import score  # noqa: E402

SET = "holdout" if "--holdout" in sys.argv else ""
BASE = ROOT / "evals" / SET if SET else ROOT / "evals"
OUT = ROOT / "evals" / "out" / ("t2-holdout" if SET else "t2")
OUT.mkdir(parents=True, exist_ok=True)
cached = "--cached" in sys.argv
rows, tot = [], {"label": 0, "found": 0, "pred": 0, "correct": 0}
level_ok = title_ok = degree_ok = 0
empty_ok = []
for post in sorted((BASE / "postings").glob("*.md")):
    n = post.stem
    label = yaml.safe_load((BASE / "labels" / f"{n}.yaml").read_text(encoding="utf-8"))
    cache = OUT / f"{n}.json"
    if cache.exists() or cached:
        pred = json.loads(cache.read_text(encoding="utf-8"))
        _, meta, _ = post.read_text(encoding="utf-8").split("---", 2)
        from apply_agent.reader import first_line_title   # same rule read() applies
        pred["title"] = first_line_title(dict(l.split(": ", 1) for l in meta.strip().splitlines())["title"]) or pred["title"]
    else:
        from apply_agent.reader import read
        from apply_agent import llm
        _, meta, body = post.read_text(encoding="utf-8").split("---", 2)
        m = dict(l.split(": ", 1) for l in meta.strip().splitlines())   # a pasted posting shows its title, company and place above the text
        pred = read(f"{m['title']}\n{m['company']} · {m['location']}\n{body}").model_dump()
        pred["_model"] = llm.last_model
        cache.write_text(json.dumps(pred, indent=1, ensure_ascii=False), encoding="utf-8")
    s = score(pred["required"], label["required"])
    for k in tot:
        tot[k] += s[k]
    norm = lambda t: re.sub(r"\s+", " ", t).strip().lower()
    level_ok += pred["level"] == label["level"]
    title_ok += norm(pred["title"]) == norm(label["title"])
    degree_ok += pred["min_degree"] == label["min_degree"]
    if not label["required"]:
        empty_ok.append((n, s["pred"]))
    rows.append(f"| {n} | {label['company']} | {s['found']}/{s['label']} | {s['correct']}/{s['pred']} | "
                f"{pred['level']}{'' if pred['level'] == label['level'] else ' ✗'} | "
                f"{pred['min_degree']}{'' if pred['min_degree'] == label['min_degree'] else ' ✗ (' + label['min_degree'] + ')'} |")
recall = tot["found"] / tot["label"]
precision = tot["correct"] / tot["pred"]
report = f"""# T2 results{' (held-out set)' if SET else ''}

| Metric | Result | Target |
|---|---|---|
| Required-skill recall | **{recall:.2f}** ({tot['found']}/{tot['label']}) | 0.85 |
| Required-skill precision | **{precision:.2f}** ({tot['correct']}/{tot['pred']}) | 0.80 |
| Level correct | **{level_ok}/{len(rows)}** | 90% |
| Title correct | **{title_ok}/{len(rows)}** | all |
| Minimum degree correct | **{degree_ok}/{len(rows)}** | (tracked) |
| Postings with no skills: skills invented | {', '.join(f'{n}: {p}' for n, p in empty_ok)} | 0 |

| # | Company | Recall | Precision | Level | Degree |
|---|---|---|---|---|---|
""" + "\n".join(rows) + "\n"
(ROOT / "evals" / ("report_t2_holdout.md" if SET else "report_t2.md")).write_text(report, encoding="utf-8")
print(report)
