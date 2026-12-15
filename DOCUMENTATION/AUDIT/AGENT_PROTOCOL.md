# Historical branch redirect — no execution authority

**STOP: this file on main is not a live handover or agent protocol. Remote develop is the sole coordination authority under the shared ChatGPT–Codex protocol v2.0.0.** Main is a stable-release branch, not a task-dispatch or handover-publication branch. Do not execute historical packets, infer ownership from this branch, publish a handover to main, or repeat a completed computation.

For every `continue`, even in a long-lived session or a checkout on main/test, discard stale coordination context and fetch the actual remote develop ref before deciding ownership. From the existing repository (read-only with respect to the checkout):

```bash
git fetch --no-tags origin refs/heads/develop:refs/remotes/origin/develop &&
snapshot=$(git rev-parse --verify refs/remotes/origin/develop) &&
git show "$snapshot:AGENTS.md" &&
git show "$snapshot:DOCUMENTATION/COLLABORATION/PROJECT.md" &&
git show "$snapshot:DOCUMENTATION/AUDIT/CONTINUATION.md"
```

Read the project-specific rules and single active packet identified by those files from the same snapshot. Check the shared protocol initially or on version change. If any fetch/read fails, stop and report remote verification failure; never fall back to main, test, a stale local copy or conversation memory. Follow the live Owner and Sequence fields. Preserve project constraints, local changes and production data; no checkout switch or scientific execution is authorized by this redirect. Publish only to develop under its live protocol. Use the common two-line response footer.

ChatGPT via GitHub: explicitly select the remote develop revision, not the default branch. The current [bootstrap](https://github.com/csoneira/mingo-computing/blob/develop/AGENTS.md), [project adapter](https://github.com/csoneira/mingo-computing/blob/develop/DOCUMENTATION/COLLABORATION/PROJECT.md), [shared protocol](https://github.com/csoneira/mingo-computing/blob/develop/DOCUMENTATION/COLLABORATION/README.md) and [sole live handover](https://github.com/csoneira/mingo-computing/blob/develop/DOCUMENTATION/AUDIT/CONTINUATION.md) are on develop.

This is a compatibility safety redirect, not a second handover or new release. No scientific source, data, tags, validation candidate or active task is changed by this file.

The superseded contents remain preserved at the immutable [previous revision](https://github.com/csoneira/mingo-computing/blob/a8b792a79dfcc56e63bebb4030127a2102d893b7/DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md) for historical evidence only.
