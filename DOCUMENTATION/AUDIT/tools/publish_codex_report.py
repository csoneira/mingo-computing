"""Publish one Codex result without manual handover editing or real-index changes."""
import argparse
from datetime import datetime
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
HANDOVER = "DOCUMENTATION/AUDIT/CONTINUATION.md"
CHECKER = "DOCUMENTATION/COLLABORATION/check_handoff.py"
REFS = ("refs/heads/develop", "refs/heads/main", "refs/heads/test")


def git(*args, env=None, data=None):
    return subprocess.run(["git", "-C", str(ROOT), *args], input=data, text=True,
                          capture_output=True, check=True, env=env).stdout.strip()


def remote():
    rows = git("ls-remote", "origin", *REFS).splitlines()
    result = {ref: sha for sha, ref in (row.split() for row in rows)}
    if set(result) != set(REFS):
        raise RuntimeError("Missing expected remote refs")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--status", choices=["EXECUTED", "PARTIAL", "BLOCKED", "INTERRUPTED"], required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.base):
        raise ValueError("Require exact fetched develop SHA")
    if ROOT != Path("/home/mingo/mingo-workspace/development/repository"):
        raise ValueError("Require permanent independent checkout")
    if any(key in os.environ for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES")):
        raise ValueError("Inherited Git redirection")
    report = args.report.resolve(strict=True)
    scratch = ROOT.parent / "scratch"
    if not report.is_relative_to(scratch) or not report.is_file() or report.stat().st_size > 65536:
        raise ValueError("Require concise existing scratch report")
    body = report.read_text(encoding="utf-8").strip()
    if not body:
        raise ValueError("Empty report")
    before = remote()
    if before[REFS[0]] != args.base:
        raise RuntimeError("Remote develop changed")
    old_text = git("show", args.base + ":" + HANDOVER)
    # Use the exact reviewed validator from the authoritative parent, not a stale worktree.
    checker_source = git("show", args.base + ":" + CHECKER)
    with tempfile.TemporaryDirectory(prefix="publish-", dir=report.parent) as tmp:
        tmp = Path(tmp)
        checker = tmp / "check_handoff.py"
        checker.write_text(checker_source, encoding="utf-8")
        api = runpy.run_path(str(checker))
        old, errors = api["parse"](old_text)
        if errors or old.get("Owner") != "CODEX" or old.get("Status") not in {"READY", "RUNNING"}:
            raise RuntimeError("Not the authorized Codex owner")
        match = re.fullmatch(r"\[(P\d+)\]\(packets/\1\.md\)", old["Packet"])
        if not match:
            raise ValueError("Invalid packet link")
        packet = match[1]
        now = datetime.now(ZoneInfo("Europe/Bucharest"))
        name = now.strftime("%Y-%m-%d_%H-%M-%S") + "_codex_" + packet.lower() + ".md"
        exchange = "DOCUMENTATION/CONVERSATIONS/" + name
        exists = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", args.base + ":" + exchange],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if exists.returncode == 0:
            raise RuntimeError("Exchange already exists")
        new = "\n".join(("# Current handover", "Sequence: " + str(int(old["Sequence"])+1),
                         "Status: " + args.status, "Owner: CHATGPT", "Packet: " + old["Packet"],
                         "Base: " + args.base, "Evidence: [result](../CONVERSATIONS/" + name + ")",
                         "Summary: " + packet + " results recorded.", "Next: ChatGPT review.",
                         "Handoff: " + now.isoformat(timespec="seconds") + " | CODEX -> CHATGPT", ""))
        evidence = f"# {packet} {args.status}\n\nRecorded {now.isoformat(timespec='seconds')}; Codex; base {args.base}.\n\n{body}\n"
        env = dict(os.environ, GIT_INDEX_FILE=str(tmp / "index"))
        git("read-tree", args.base, env=env)
        for target, content in ((HANDOVER, new), (exchange, evidence)):
            blob = git("hash-object", "-w", "--stdin", data=content)
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{target}", env=env)
        tree = git("write-tree", env=env)

        def in_tree(target):
            result = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-t", tree + ":" + target],
                                    text=True, capture_output=True)
            return result.returncode == 0 and result.stdout.strip() == "blob"

        errors = api["validate"](new, handover_path=HANDOVER, exists=in_tree,
                                 previous=old_text, expected_base=args.base)
        if errors:
            raise RuntimeError("; ".join(errors))
        changes = set(git("diff-tree", "--no-commit-id", "--name-status", "-r", args.base, tree).splitlines())
        if changes != {"M\t" + HANDOVER, "A\t" + exchange}:
            raise RuntimeError("Unexpected report paths")
        commit = git("commit-tree", tree, "-p", args.base, "-m", "Codex: record " + packet + " result")
        (report.parent / "report_commit.txt").write_text(commit + "\n")
        if remote() != before:
            raise RuntimeError("Remote refs changed before publication")
        git("push", "origin", commit + ":refs/heads/develop")
        after = remote()
        if after[REFS[0]] != commit or any(after[r] != before[r] for r in REFS[1:]):
            raise RuntimeError("Publication or branch verification mismatch")
        print(f"Published {packet} {args.status}, sequence {int(old['Sequence'])+1}: {commit}")


if __name__ == "__main__":
    main()
