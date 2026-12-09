# A-001 ancillary validation handover

**Status: BLOCKED. Next responsible agent: ChatGPT.** The authorized ancillary compilation succeeded, but the specified test suite found a common runtime defect. Per packet stop conditions, no product plots, real-acquisition ancillary commands, B reconstruction, or calibration comparison were run. No source, test, configuration, acquisition, or J-006 output was changed.

## Revisions and environment

- Repository: `csoneira/mingo-computing`; branch `rewrite/step1-essential`; worktree `/home/mingo/mingo-step1-essential`.
- Starting local HEAD was `69b39a107c4137facd98e71bff59bf890e6e3c06`, clean and equal to origin. `git fetch origin` found two commits; `git merge --ff-only origin/rewrite/step1-essential` advanced to `530ada69252575e315ee931fec5910dd310719ea`.
- Applicable ancillary checkpoint: code `68e2b561553fd7f7b88b5e1e7aa4066591746a85` and the final fixture clarification included by `530ada69252575e315ee931fec5910dd310719ea`.
- Interpreter: `/home/mingo/mingo-computing/.venv/bin/python`. Output root: `/home/mingo/a001-ancillary-20261209/`; it was new and created for this packet.
- Existing stash `stash@{0}: On main: preserve unrelated workspace changes during docs push` remains untouched.

## Executed validation

From the repository root, with one BLAS/OMP/MKL thread and `MPLBACKEND=Agg`:

```bash
git ls-files --error-unmatch PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/test_ancillary.py

git ls-files -z 'PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/*.py' \
  | xargs -0 /home/mingo/mingo-computing/.venv/bin/python -m py_compile

/home/mingo/mingo-computing/.venv/bin/python -u -m pytest -q \
  PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/test_ancillary.py
```

The tracked-path check exited **0** and compilation exited **0**. Pytest exited **1**: **7 failed, 8 passed in 3.78 s**. Log: `/home/mingo/a001-ancillary-20261209/logs/pytest.log`; compile log: `/home/mingo/a001-ancillary-20261209/logs/py_compile.log`.

All seven failures raise `ValueError: Product outside diagnostic task scope` at `ANCILLARY/completed.py:147`. Failing cases:

- Task 0, 1, 2, and 3 plot smoke tests;
- empty Task 0 `selftrigger_raw` and `auxiliary` populations;
- paired calibration observables while reading the cleaned product.

Task 4 plot smoke and the other eight tests passed. These tests use temporary fixtures; they did not read or modify the J-006 acquisition roots.

## Diagnosis and stop condition

Read-only inspection of `CompletedAcquisition.__init__` shows that `for task, prefix in enumerate(PREFIXES)` reuses the constructor's `task` argument. After registration, the value is 4. The following `allowed_products` expression therefore selects `{"fitted", "fitted_science"}` for non-Task-4 views, including views constructed with `task=None`. The rejected requests for `raw`, `cleaned`, `calibrated`, `listed`, `selftrigger_raw`, `auxiliary`, and `cleaned` in the calibration comparison are a single scope-allowlist defect.

This is an actual ancillary runtime failure, not a command/path issue. Local Codex made no repair. Execution stopped here as required; no J-006 roots or pinned artifacts were hashed for an A-001 before/after comparison, because no packet-authorized command had touched them and the packet requires stopping on the first actual failure. No product CLI, PNG, Task 0 empty-population standalone invocation, independent B reconstruction, or pooled-vs-independent comparison was run. No numerical or calibration conclusion is available.

## Repository and handover state

The J-006 checkout remains unchanged; the diff since that handover contains only the supplied ancillary modules/tests and documentation. No tracked code/config/test changes were made in this execution. The stash is preserved. No CI result was produced for A-001. PR #5, `main`, production data, and cron were not touched.

A-001 is **BLOCKED** pending ChatGPT’s source correction and a replacement READY packet for the remaining validation. The rerun must start with the ancillary compile/test stage; only after that passes should it continue to immutable input checks, plot CLI validations, and the explicitly permitted independent-B calibration comparison. See the machine-readable record in `A001_VALIDATION_EVIDENCE.json`.


## Follow-up correction and regression rerun

At the user's request, the variable-shadowing defect was corrected in code commit `a3b58abd01d17d2b4647700db5c822801f69795b`. The registration loop now uses `task_index`, leaving the constructor's requested `task` scope intact. A regression test asserts allowed product sets for Tasks 0–4 and the unscoped calibration-comparison view. No scientific reconstruction, calibration, acceptance, or production code changed.

From `/home/mingo/mingo-step1-essential`, using `/home/mingo/mingo-computing/.venv/bin/python`, the changed Python files compiled with exit **0**. The complete focused ancillary suite passed: **16 passed in 20.80 s**, exit **0**, no warnings. Exact logs: `/home/mingo/a001-fix-rerun-20261209/logs/py_compile.log` and `/home/mingo/a001-fix-rerun-20261209/logs/pytest.log`. The earlier 7-fail/8-pass result remains recorded above as the original defect reproduction.

The real J-006 ancillary plots, immutable-input hash checks, independent-B reconstruction, and calibration comparison remain unexecuted. They require ChatGPT to review the code fix and issue a replacement READY packet. Thus the original A-001 execution is handed back as **BLOCKED pending ChatGPT review/reissue**, with its initial software-test blocker now corrected. No CI result is claimed.
