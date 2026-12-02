# Audit brief: flag anything suspicious

You are one of 3 independent auditors of a university data-engineering pipeline that is being built right now. **You are read-only.** Don't edit or delete any project file, and don't run pip. You may write scratch scripts and images only under `docs/audit/scratch_<your-name>/`. Your one deliverable is `docs/audit/<your-name>.md`.

## Context
- Repository: `E:\CEDT\4_Y2T1\DSDE\DSDE_project`. Windows 11, Python at `.venv\Scripts\python.exe` (pandas, duckdb, opencv, torch, ultralytics are available). Run project modules with `PYTHONPATH=src`.
- Read first:
  - `THESIS.md`: the research question, near vs far taxi share.
  - `DE_DECISIONS.md`: all agreed decisions Q1 to Q23, plus verified facts.
  - `docs/tasks/sources_and_context.md`: the spec given to another agent who is building the extra data sources right now. Their files (`src/cctv/sources/*`, `src/cctv/silver_context.py`) may be half-written; judge what exists.
  - The course brief: `C:\Users\PP\.t3\userdata\attachments\4787cd28-b1d8-4d65-967d-14a5c075530b-74ebd17f-972d-4bdb-88f6-ff0218520f4c-pdf.pdf`, 11 slides.
- Code: `src/cctv/*.py` (pipeline steps), `flows/pipeline.py` (Prefect), `tests/`.
- Raw images: `E:\CEDT\4_Y2T1\cctv_images(1)\cctv_images\<camera_id>\*.jpg` (352×288 frames). Note the trap list in `DE_DECISIONS.md` and `src/cctv/images.py`.
- Outputs:
  - A finished 2-camera test run (cameras 176 and 177) is in `data_slice/` (bronze, silver, gold).
  - A full 100-camera run is in progress in `data/`: detection shards appear in `data/silver/detections/` as cameras finish, and the log is `data/logs/full_detection.log`. Don't start GPU jobs of your own; the GPU is busy.
- Timeline: the submission is due Sun 6 Dec 2026. Today is Wed 2 Dec. Prefer findings that change a result or could cost marks over style nits.

## What counts as a finding
Something that is wrong, or likely to be wrong, with evidence: a file and line, a number, or an image you looked at. For each finding give:
- **severity**: blocker (the result would be wrong or a requirement unmet), major, or minor
- **evidence**: how you know
- **suggested fix**: one or two sentences

Also list what you checked and found fine, in one line each, so the parent knows what is covered.

Keep the report under 120 lines. Finish with a reply of at most 10 lines summarising your top findings.
