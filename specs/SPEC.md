# Apply Agent: spec

Status: draft v0.1 · 2026-12-25

## 1. Problem

Applying for a job or internship well takes 30 to 60 minutes per posting. You rewrite the CV around the posting's words, check it survives the company's applicant tracking system (ATS), write a cover letter, fill the form, and keep track of where you applied. Most students skip these steps and send one generic CV everywhere, and ATS filters drop it before a person reads it.

## Target user for v1

A final-year student in Egypt: internships first, then junior roles, **in Egypt or fully remote**. A posting abroad that needs relocation is not eligible.

## 2. Goal

Paste a job or internship posting and get, in under 2 minutes:

1. **A match report:** a score, the required skills you have, the ones you miss, and what to learn first.
2. **A tailored CV:** one column, ATS-safe, in DOCX and PDF, built only from facts in your profile.
3. **An ATS check:** the CV parsed back the way an ATS reads it, with section recovery and keyword coverage.
4. **A cover letter** for this posting.
5. **An application, if you want it:** the agent fills the employer's form and stops for your approval before it submits.
6. **A tracker row:** company, role, date, link, status.

## 3. Rules that never change

- **R1. No invented facts.** Every company, title, date, number, degree and skill in an output must exist in the profile. A verifier checks this on every output, and the target is zero violations. For a team project the CV names it as a team project and claims only `my_part`, never the whole team's work.
- **R2. A human approves every submission.** The agent never presses the final submit without an explicit yes for that application.
- **R3. Respect the sites.** No CAPTCHA solving, no bypassing bot protection, no automation where a site's terms forbid it (LinkedIn included). On those sites the agent prepares everything and opens the page; you submit.
- **R4. Personal data stays local.** The profile, CVs and tracker are git-ignored and never leave the machine except to the LLM API call that writes text.

## 4. Out of scope for v1

- Mass applying (many postings with one click)
- Scraping sites that forbid it (LinkedIn, Wuzzuf): you paste those postings
- Interview preparation

## 5. Design

```mermaid
flowchart LR
  P[Posting text or URL] --> R[Reader agent<br/>title, level, required and nice skills]
  F[(Profile<br/>profile.yaml)] --> M
  R --> M[Matcher<br/>keywords + meaning]
  M --> W[Writer agent<br/>pick, order, rephrase]
  W --> V{Verifier agent<br/>no invented facts<br/>ATS check}
  V -- fails, up to 3 tries --> W
  V -- passes --> O[CV DOCX/PDF<br/>cover letter<br/>match report]
  O --> A[Apply agent<br/>fills the form]
  A --> H{You approve?}
  H -- yes --> S[Submit + tracker row]
```

- **Profile** (`profile.yaml`): everything about you, written once. It includes contact details, education, experience bullets with numbers, projects, skills and languages. It can be imported from an existing CV.
- **LLM:** Gemini, with the key from the environment. Every LLM step has a non-LLM check after it.
- **Stack:**
  - Python 3.12
  - pydantic for the schemas
  - python-docx and a PDF writer for output
  - pdfminer to read files back as an ATS does
  - Playwright for forms
  - a small web UI
  - pytest

## 6. Tasks

Each task is done only when its test passes. Tests are written before the code.

| # | Task | Test and pass bar |
|---|---|---|
| T1 | Profile schema + import from an existing CV (PDF or DOCX) | 3 real CVs imported; 95% or more of fields match a hand-made answer |
| T1c | GitHub import: every repo becomes a project (description, topics, languages, README summary, last push), private ones only when named | On the real account, every non-fork repo with something to say is imported, no duplicate of a hand-written project or job |
| T2 | Posting reader: title, level, required and nice-to-have skills | 20 hand-labelled postings; 85% or more of required skills found, 80% or more precision |
| T3 | Match score: keyword overlap + embedding similarity | On 10 postings, the order of the scores agrees with a hand ranking (Spearman 0.7 or more) |
| T4 | CV writer: choose, order and rephrase bullets with the posting's words; pick the 2 to 4 GitHub projects that best match the posting (a data role gets the data projects, a football role gets the football ones) | R1 verifier finds 0 invented facts on all 20 postings |
| T5 | ATS check: render, extract text, find sections and keywords | 100% of sections recovered; keyword coverage reported before and after tailoring |
| T6 | Export: one-column DOCX and PDF template | Both files open; extracted text equals the source content |
| T7 | Cover letter | 0 invented facts; 250 words or fewer; names the company and the role |
| T8 | Web UI: paste a posting, download the files | One full posting done in under 2 minutes |
| T9 | Tracker: CSV/XLSX of applications and status | Every generated or submitted application adds one row |
| T10 | Apply agent for open forms (Greenhouse, Lever, Workable, simple company forms) | On 5 test forms, 100% of required fields filled correctly; it stops before submit every time |
| T12 | Daily finder: public job boards of about 120 Egyptian startups; new internship or junior tech postings in Egypt or remote are read, scored and emailed every morning | Each posting is reported once; a bad page does not stop the run; dry run on 2026-12-25 read 65 jobs on 11 boards |
| T13 | Speculative applications: for each target company or club (no open posting), a tailored CV and a short email, checked by the same verifier and saved for review | 20 prepared, 0 invented facts, 0 sent without a yes |
| T14 | Reply watch: the daily run reads the inbox (IMAP, read-only) and emails a note for each reply or bounce from an address we wrote to | 0 false alerts from other senders; a bounce is flagged as one |
| T11 | Other sites (LinkedIn, Wuzzuf, ...): prepare, open the page, copy-ready answers | The page opens with the files and answers ready; nothing is submitted by the agent |

Order: T1 → T1c → T2 → T3 → T5 → T4 → T6 → T7 → T8 → T9 → T10 → T11. The ATS check (T5) comes before the writer (T4) so the writer is measured from its first version.

## 7. Evaluation set

- 20 real postings in `evals/postings/`: internships and junior roles in data, AI and software, in Egypt and remote. Each has a hand-written answer file with the required skills, the nice-to-have skills and the level.
- 1 profile in `evals/profile.example.yaml`. It is fictional, so the evals can be public.
- `make eval` runs every metric and writes `evals/report.md`. A change that lowers a metric does not merge.

## 8. Metrics we watch

| Metric | Target |
|---|---|
| Invented facts per output | 0 |
| Required-skill recall (T2) | 0.85 or more |
| ATS section recovery | 100% |
| Keyword coverage after tailoring | 20 points or more above the generic CV |
| Time per application | under 2 minutes |
| Real reply rate (after 1 month) | measured, compared with the generic CV |

## 9. Workflow

For every task:

1. Write a short spec for the task in `specs/tasks/Tn.md`: inputs, outputs and the pass bar.
2. Write the tests and the eval case first. They fail.
3. Implement until the tests pass.
4. Run `make eval` and record the numbers in the task file.
5. Review by hand, then merge. CI runs the tests on every push.
