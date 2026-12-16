# Development, validation and stable releases

**Transition approved 2026-12-16:** the user selected single permanent main and configurable external products storage. [Single-main migration](SINGLE_MAIN_MIGRATION.md) and [versioning policy](../../VERSIONING.md) govern the transition; current develop authority remains in force only until verified main cutover. Do not promote via test as a new routine step. The three-branch text below documents the retiring workflow and is not the target architecture.

Adopted 2026-12-14 from the user's supplied Alberto Fernández Suárez software-development recommendations. This is the permanent MINGO workflow; it does not change scientific or operational contracts.

| Branch | Responsibility |
|---|---|
| develop | All routine implementation, defect fixes, experimental work and focused regressions. |
| test | Reviewed coherent candidate snapshots, software and independent model validation. |
| main | Accepted stable releases, identified by immutable SemVer tags. |

Promote develop to test through a reviewed PR when a coherent candidate is ready. Prefer one merge commit per candidate (clean first-parent history, retained ancestry), not repeated unrelated fixes or force updates. Freeze the candidate revision during validation. Correct failures in develop and promote a corrected candidate. Main receives only an accepted test revision through a reviewed PR with explicit release authorization. No automatic promotion, tagging, service activation, production data changes or deployment. Keep main protected; configure test protection separately when authorized. Preserve history and existing refs during the transition.

## Acceptance

- Software tests: focused unit tests for essential modules and integration tests for public contracts; regressions for confirmed defects. Existing CI runs on develop, test and main and PRs to test/main.
- Model-based tests: independent, previously accepted scientific references, fixed configuration/input and seeds where appropriate, declared tolerances for stochastic observables, populations, units, and provenance. Do not equate agreement between two calls to the same kernel with independent model validation. Do not replace accepted references merely to make a test pass.
- Candidate: record exact revision, reference identities, environment, test results, known limits, and relevant resource/operational checks. For Digital Twin changes preserve DAT/header physical hash/master CSV and test intermediate reuse and realistic resource bounds. For reconstruction preserve Tasks 0–4 contracts. No production data mutation for testing.
- Release: choose the version against the previous official release and public compatibility contract. MAJOR for incompatible changes, MINOR for backward-compatible features, PATCH for backward-compatible fixes. Tag the accepted main commit (e.g. v1.2.3), never move an existing release tag, document compatibility and practical upgrade instructions. Do not invent the initial version or tag unvalidated work.

## Code and usability

Prefer single-responsibility, self-explanatory functions and concise docstrings for non-obvious contracts. Keep one scientific implementation; share kernels across entry points rather than maintain competing versions. Keep configurations readable, validate dependencies and reject invalid combinations clearly. Provide a straightforward run command and small runnable examples with expected results as interfaces mature. Maintain a concise practical user manual alongside changes to supported behavior; avoid exhaustive function documentation and premature manuals for experimental interfaces.

## Migration

Develop inherits all work at 830736c08c3c5db1bf2c565cc9b9e92316306128; test starts from the stable main revision a8b792a79dfcc56e63bebb4030127a2102d893b7. The earlier topic is preserved, but is no longer an active development source. PR #12 is superseded by this branch structure; do not merge it into main. The current handover on develop is the sole authority for local packets and reports. Codex reports validation outcomes directly to develop without moving the frozen test candidate.
