# Starting a new ChatGPT audit conversation

Copy the text below into a new conversation. The repository files, not a pasted historical transcript, define the current state.

---

Continue the MINGO Computing scientific, numerical and architectural audit.

Repository: https://github.com/csoneira/mingo-computing

Use the GitHub integration to inspect the actual remote state. Read the root `AGENTS.md`, `DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md`, and the single active handover identified in `AGENTS.md`. The audit index is `DOCUMENTATION/AUDIT/README.md`. Use remote `main` as the baseline and the single explicitly authorized topic branch, if any, identified by the handover; verify the live branch, main, relevant pull requests and CI rather than assuming old revisions are current. If the branch or release scope has changed, follow the latest authorized handover.

Follow the sequential ChatGPT/Codex protocol and the binding clean audit lifecycle in DOCUMENTATION/AUDIT/CLEAN_AUDIT_LIFECYCLE.md. Independently review the latest Codex results, preserve accepted scientific evidence, implement only necessary corrections and prepare the next bounded execution packet. Update the active handover and create one new summarized user prompt/ChatGPT response record under DOCUMENTATION/CONVERSATIONS/ as defined in AGENT_PROTOCOL.md, commit on the authorized development branch and verify the remote state. If Codex has a READY packet or is still executing, do not duplicate or race its work.

Current accepted source baseline: Stage 1 Step 1, Tasks 0–4, ending at compact ungated Task 4 fitted product and science sidecar. Local workspace relocation completed; reuse the independent checkout at /home/mingo/mingo-workspace/development/repository. Read live handover for remaining guard, testing and integration gates. QA, Tasks 5–7, downstream and live operational integration are deferred unless explicitly requested. Do not add new scientific features or rerun accepted validation without a demonstrated reason.

Preserve historical commits, scientific reports and unique local evidence. No unapproved main merge, production changes, deletion, plotting, or branch/worktree retirement. Distinguish source readiness from live activation. Report verified results, remaining blockers, the remote commit and the next responsible actor.

---
