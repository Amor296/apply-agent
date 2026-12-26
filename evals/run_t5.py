"""T5 + T6: render the 20 tailored CVs (out/t4) and the generic CV to DOCX and PDF, read them back like an ATS.

Local only (needs profile.yaml and out/t4). Files go to out/cv/ (git-ignored); only numbers are printed.
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apply_agent.ats import check  # noqa: E402
from apply_agent.profile import load  # noqa: E402
from apply_agent.render import to_docx, to_pdf  # noqa: E402
from apply_agent.writer import generic  # noqa: E402

profile = load(ROOT / "profile.yaml")
out = ROOT / "out" / "cv"
out.mkdir(parents=True, exist_ok=True)
g = generic(profile)
agg = {"files": 0, "sec": 0, "sec_all": 0, "order": 0, "lines": 0, "lines_all": 0, "email": 0, "phone": 0, "pages": []}
cov = {"generic": [], "tailored": []}
top = {"generic": [], "tailored": []}
lost = []
for f in sorted((ROOT / "out" / "t4").glob("*.json")):
    cv = json.loads(f.read_text(encoding="utf-8"))[0]
    posting = yaml.safe_load((ROOT / "evals" / "labels" / f"{f.stem}.yaml").read_text(encoding="utf-8"))
    for name, c in (("tailored", cv), ("generic", g)):
        for render, ext in ((to_docx, "docx"), (to_pdf, "pdf")):
            path = render(c, out / f"{f.stem}-{name}.{ext}")
            r = check(path, c, posting)
            if name == "tailored":
                a, b = map(int, r["sections"].split("/")); agg["sec"] += a; agg["sec_all"] += b
                a, b = map(int, r["content"].split("/")); agg["lines"] += a; agg["lines_all"] += b
                agg["order"] += r["sections_in_order"]; agg["email"] += r["email"]; agg["phone"] += r["phone"]; agg["files"] += 1
                lost += [f"{f.stem}.{ext}: {x}" for x in r["lost_lines"]]
                if ext == "pdf":
                    from pypdf import PdfReader
                    agg["pages"].append(len(PdfReader(str(path)).pages))
            if ext == "pdf":
                cov[name].append(r["coverage"]); top[name].append(r["top_third"])
n = agg["files"]
mean = lambda xs: 100 * sum(xs) / len(xs)
print(f"""
| Metric (tailored CVs, {n} files: 20 DOCX + 20 PDF) | Result | Target |
|---|---|---|
| Sections recovered | **{agg['sec']}/{agg['sec_all']}** | 100% |
| Sections in the right order | **{agg['order']}/{n}** | all |
| Lines recovered word for word | **{agg['lines']}/{agg['lines_all']}** | 100% |
| Email / phone found | **{agg['email']}/{n} / {agg['phone']}/{n}** | all |
| PDF pages (min-max) | {min(agg['pages'])}-{max(agg['pages'])} | 1-2 |

| Keywords, read back from PDF | Generic CV | Tailored CV |
|---|---|---|
| Required items named anywhere | {mean(cov['generic']):.0f}% | {mean(cov['tailored']):.0f}% |
| Required items named in the top third | {mean(top['generic']):.0f}% | **{mean(top['tailored']):.0f}%** |
""")
for x in lost[:8]:
    print("lost:", x)
