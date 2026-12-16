# Single-main development and release workflow

User approved 2026-12-16. One permanent source and coordination branch main; one continuously operating MINGO installation. Old develop/test histories are consolidated in main; branch references are retired by user authorization after ancestry verification. Temporary feature branches optional for unusually risky changes. Branches are software versions, not scientific storage locations.

Remote main may contain integrated unreleased changes while the installed principal checkout remains at a previously accepted revision. No automatic production update or deployment; check actual installed revision and active writers. Diagnose operational logs in the actual installation. Reproduce relevant failures with exact input and isolated outputs in the existing manual validation workspace. Prefer focused fixes and reusable regressions to repeated audits.

## Acceptance and release

- Focused software and independent model-based scientific tests, CI and exact commit/config/input identities; preserve DAT/header/hash, schemas, units, calibration and reference tolerances. No production data mutation for tests.
- Evaluate each change against last released version using [VERSIONING.md](../../VERSIONING.md). Record impact, compatibility/scientific consequences and migration needs. VERSION is candidate version, not installed version. Initial candidate 1.0.0-rc.1, stable 1.0.0 only after qualified continuous operation. Changelog records changes and release evidence.
- Integrate reviewed changes on main. Release tag vMAJOR.MINOR.PATCH[-prerelease] only on exact accepted revision, explicit approval; no tag reuse or force. Source integration, release and operational installation are distinct.
- Deploy at safe processing boundary with rollback, exact version, config/data ownership, sufficient storage, preserved local work and user-authorized operation. Verify actual processing and dashboard, not only CI. Never reset/clean or discard operational data. Git rollback alone cannot undo scientific writes.
- Central config CONTEXTUAL/CONFIG/config_paths.yaml, products_root /home/data/mingo-computing-products. Existing layout remains active until qualified cutover. No branch-specific scientific data roots.

See [migration record](SINGLE_MAIN_MIGRATION.md) for preserved historical branch evidence.
