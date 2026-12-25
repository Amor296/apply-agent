"""T3: score the real profile against the 10 held-out postings and compare with the frozen hand ranking.

Runs locally only (needs profile.yaml). Postings come two ways: the hand labels (tests the matcher alone)
and the reader's output (tests reader + matcher, as the app will run).
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apply_agent.matcher import match  # noqa: E402
from apply_agent.profile import load  # noqa: E402

profile = load(ROOT / "profile.yaml")
hand = [r["posting"] for r in yaml.safe_load((ROOT / "evals" / "t3_ranking.yaml").read_text(encoding="utf-8"))]


def spearman(a, b):
    """Rank correlation of two orderings of the same items (ties broken by input order)."""
    n = len(a)
    ra, rb = {x: i for i, x in enumerate(a)}, {x: i for i, x in enumerate(b)}
    return 1 - 6 * sum((ra[x] - rb[x]) ** 2 for x in a) / (n * (n * n - 1))


out = ["# T3 results (held-out postings, real profile)\n"]
for source in ("labels", "reader"):
    rows = []
    for n in hand:
        if source == "labels":
            posting = yaml.safe_load((ROOT / "evals" / "holdout" / "labels" / f"{n}.yaml").read_text(encoding="utf-8"))
        else:
            posting = json.loads((ROOT / "evals" / "out" / "t2-holdout" / f"{n}.json").read_text(encoding="utf-8"))
        m = match(profile, posting)
        rows.append((n, posting.get("company", ""), m))
    order = [n for n, _, m in sorted(rows, key=lambda r: -r[2].score)]
    rho = spearman(hand, order)
    out.append(f"## Postings from the {source}: Spearman **{rho:.2f}** (target 0.70)\n")
    out.append("| Hand rank | # | Company | Score | Eligible | Missing (required) |\n|---|---|---|---|---|---|")
    for i, (n, co, m) in enumerate(rows, 1):
        out.append(f"| {i} | {n} | {co} | {m.score} | {'yes' if m.eligible else 'no: ' + '; '.join(m.reasons)} | {', '.join(m.missing[:6])} |")
    out.append(f"\nMatcher order: {order}\n")
text = "\n".join(out)
print(text)
