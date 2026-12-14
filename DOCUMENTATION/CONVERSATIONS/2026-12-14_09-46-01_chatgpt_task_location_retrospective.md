# Retrospective record: location of canonical task scripts

Recorded 2026-12-14T09:46:01+02:00. Original exchange earlier today, exact time unknown; log deferred because Codex was executing DT002. Agent ChatGPT; inspected topic 2af056fd96d3c47b7ae80851412fbd72f9c6be4b, main db992d2d4d679b7b91c837b3e27e94b460dfb6fa.

User asked why new Step1/Step2 task scripts were not visible in production EVENT_DATA. Verified remote tree: latest rewritten Tasks0–4 occupy EVENT_DATA/COIN_TRIGGER/TASK_0..4, guide_step1.py and ingest_step1.py at EVENT_DATA, prior scripts preserved in legacy/. Main still had additive STEP_1/COIN_TRIGGER alongside legacy canonical paths. STEP_1 directory on topic retains tests; Step2 science remains deferred, existing Task5 legacy. Explained difference between independent development checkout and canonical production. No source or production changes made in that exchange.
