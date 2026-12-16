# MINGO semantic versioning policy

Adopted by user 2026-12-16 as part of single-main migration. See [SemVer 2.0.0](https://semver.org/). Git archive tags are historical; no formal semantic-version tag or GitHub release was found at adoption. `VERSION` contains the next candidate, not an installed/released version. Initial target `1.0.0-rc.1`; stable `1.0.0` only after successful operational qualification and acceptance of the public compatibility contract. No tag yet.

## Public compatibility contract

Document supported CLI/configuration keys and behavior; DAT format, CSV and parquet schemas and field semantics, units, calibration provenance, reconstruction and simulation product conventions, stable dashboard/API interfaces, and migration guarantees. Internal file structure alone is not public unless documented or required by downstream consumers. Preserve existing scientific data and reproducibility.

- PATCH: backward-compatible correction to intended behavior (including a numerical bug fix with documented scientific impact).
- MINOR: compatible new observable, capability, API extension, or deprecation.
- MAJOR: incompatible contract change, e.g. changed field units/meaning or required schema/config incompatibility. If corrected values change previously promised scientific semantics or require incompatible consumer changes, treat as MAJOR, not a routine PATCH.
- DOCS/INTERNAL: no public release increment required on its own; still record the decision. Group unreleased changes and select the highest required increment against the previous released version. Each distinct accepted release has an immutable v-prefixed tag; never move a tag.

For each substantive change, record the proposed impact (none/patch/minor/major), justification, affected scientific products, compatibility/migration requirements, exact tested commit/config, and next release version in the exchange/release notes. During initial RC qualification, new incompatible or compatible corrections can advance the release candidate suffix before 1.0.0; never reuse an already released candidate tag. Record code SHA, software version, config identity and input provenance in future generated products and monitoring; version number alone is insufficient. Distinguish remote candidate version from the installed producer version. Do not assign new provenance retrospectively. Release publication and operational deployment remain separate explicit steps. No automatic version bump on every documentation/handoff commit.
