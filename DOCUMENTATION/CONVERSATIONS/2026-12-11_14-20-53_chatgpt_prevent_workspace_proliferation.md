# Prevent recurrence of audit workspace proliferation

## Metadata
- Recorded: 2026-12-11T14:20:53+02:00 (retrospective; original exchange exact time unavailable)
- Agent: ChatGPT
- Branch: maintenance/local-workspace-consolidation
- Revision observed at exchange: b272cb7ccd9ab4db3dead3485d31059d340879f3
- Packet: L002R4 running

## User prompt
Codex is running; meanwhile ensure the workspace proliferation cannot recur and audits and tests become cleaner.

## Agent response
Reviewed protocol, workspace plan, CI and .gitignore. Identified checkout proliferation, dirty experimental configurations, ignored generated output, production-linked worktrees, repeated scripts and lack of mandatory run closure. Proposed one independent checkout, external per-run scratch/evidence, explicit configuration provenance, mandatory pre/postflight, versioned guard and shared test runner. Prepared and tested read-only guard (9 synthetic tests passed); no branch write while Codex executing. Stronger OS isolation remains separate.

## Decisions and authorizations
Prevention becomes permanent collaboration policy; keep existing scientific acceptance criteria, no production changes, no automatic deletion.

## Implementation and verification
Guard prototype and policy prepared; standardized runner not implemented at that time. Publication deferred to next safe turn.

## Problems and limitations
Guard is not a sandbox; cannot guarantee arbitrary code never writes outside roots.

## Next action
Publish policy and tested guard at next safe handover, implement runner before scientific audit resumes.
