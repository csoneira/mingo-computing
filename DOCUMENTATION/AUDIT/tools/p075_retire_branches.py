"""P075: retire exactly the two consolidated refs; install local main bootstrap."""
import json
import os
from pathlib import Path
import subprocess
import time
import traceback
from workspace_guard import assert_clean_workspace

REPO=Path(__file__).resolve().parents[3]
WS=REPO.parents[1]
RUN=WS/"development/scratch/P075/run_001"
PROD=Path("/home/mingo/mingo-computing")
TIPS={"develop":"5157a89147214963af46992f68818cd27f712371","test":"f5e0ef7745486d92ba5f8b3dcfbbe2718719b7c3"}
BOOTSTRAP="# MINGO local Codex bootstrap (main only)\n\nThis principal checkout can lag remote main for operational safety. Do not follow stale installed coordination instructions. On every continuation use the existing independent repository /home/mingo/mingo-workspace/development/repository to fetch only main nonforced:\n\ngit -C /home/mingo/mingo-workspace/development/repository fetch --no-tags origin refs/heads/main:refs/remotes/origin/main\n\nPin the fetched origin/main SHA; read AGENTS.md, DOCUMENTATION/COLLABORATION/PROJECT.md, DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md, DOCUMENTATION/AUDIT/CONTINUATION.md and the single linked packet/result from that SHA using git show. Main is the only authority; do not fetch, switch to, recreate or publish to develop/test. Dispatch only by current Owner. Respect remote scientific/operational safety rules; no live update, data move or activation without explicit authorization. This local file is only a bootstrap, not a second handover.\n"

def git(repo,*args,ok=(0,)):
    result=subprocess.run(["git","-C",str(repo),*args],capture_output=True,timeout=45,
        env=dict(os.environ,GIT_OPTIONAL_LOCKS="0"))
    if result.returncode not in ok:
        raise RuntimeError("Git "+args[0]+" failed: exit "+str(result.returncode))
    return result.stdout.decode().strip(),result.returncode

def heads():
    out,_=git(REPO,"ls-remote","--heads","origin")
    return {ref:sha for sha,ref in (line.split() for line in out.splitlines())}

def bootstrap(record):
    if PROD.resolve(strict=True)!=PROD or git(PROD,"branch","--show-current")[0]!="main":
        raise RuntimeError("Principal checkout identity/branch differs")
    before=git(PROD,"rev-parse","HEAD")[0]
    state=git(PROD,"status","--porcelain=v1","--untracked-files=no")[0]
    if state:
        raise RuntimeError("Preserve principal tracked modifications")
    path=PROD/"AGENTS.override.md"
    if git(PROD,"ls-files","--","AGENTS.override.md")[0]:
        raise RuntimeError("Tracked override requires review")
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.read_text()!=BOOTSTRAP)):
        raise RuntimeError("Existing local override differs; preserve it")
    if not path.exists():
        excluded,rc=git(PROD,"check-ignore","-q","--","AGENTS.override.md",ok=(0,1))
        if rc==1:
            exclude=PROD/".git/info/exclude"
            if exclude.is_symlink() or not exclude.is_file() or exclude.stat().st_size>1048576:
                raise RuntimeError("Local exclude file unavailable or unsafe")
            previous=exclude.read_bytes()
            (RUN/"principal_git_exclude.before").write_bytes(previous)
            with exclude.open("ab") as stream:
                stream.write(b"\n/AGENTS.override.md\n")
        with path.open("x",encoding="utf-8") as stream:
            stream.write(BOOTSTRAP)
    git(PROD,"check-ignore","-q","--","AGENTS.override.md")
    if path.read_text()!=BOOTSTRAP or git(PROD,"rev-parse","HEAD")[0]!=before or git(PROD,"status","--porcelain=v1","--untracked-files=no")[0]!=state:
        raise RuntimeError("Principal bootstrap verification failed")
    record("Principal bootstrap",dict(path=str(path),main_only=True,installed_revision=before,tracked_state_unchanged=True))

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    status=1
    rev=git(REPO,"rev-parse","HEAD")[0]
    with (RUN/"report.md").open("x") as stream:
        def record(key,value):
            line=key+": "+json.dumps(value,default=str,sort_keys=True)
            print(line,flush=True)
            print(line,file=stream,flush=True)
        record("Revision",rev)
        try:
            assert_clean_workspace(WS,"main",rev)
            record("Preflight guard","PASS")
            before=heads()
            if before.get("refs/heads/main")!=rev:
                raise RuntimeError("Remote main differs")
            for name,sha in TIPS.items():
                if before.get("refs/heads/"+name)!=sha:
                    raise RuntimeError("Historical remote ref differs: "+name)
                git(REPO,"merge-base","--is-ancestor",sha,rev)
            record("Verified integrated tips",TIPS)
            # Explicitly authorized exact-tip deletion only. No commit is rewritten.
            # Atomic and lease-protected: if either tip moved, neither is deleted.
            git(REPO,"push","--atomic",
                *["--force-with-lease=refs/heads/"+name+":"+sha for name,sha in TIPS.items()],
                "origin",*[":refs/heads/"+name for name in TIPS])
            after=heads()
            if after!={key:sha for key,sha in before.items() if key not in {"refs/heads/"+name for name in TIPS}}:
                raise RuntimeError("Remote refs differ from expected retirement")
            record("Remote branch retirement",dict(removed=list(TIPS),remaining=sorted(after),main_unchanged=True))
            # Remove only integrated old local refs in the validation checkout.
            # Leave any unique local commits untouched, even if they have old names.
            retained=[]
            for name in TIPS:
                for prefix in ("refs/heads/","refs/remotes/origin/"):
                    ref=prefix+name
                    sha,rc=git(REPO,"show-ref","--verify","--hash",ref,ok=(0,1,128))
                    if rc!=0:
                        continue
                    _,rc=git(REPO,"merge-base","--is-ancestor",sha,rev,ok=(0,1))
                    if rc==1:
                        retained.append(ref)
                        continue
                    git(REPO,"update-ref","-d",ref,sha)
                    record("Removed integrated local ref",ref)
            record("Unique local refs preserved",retained)
            bootstrap(record)
            status=0 if not retained else 1
        except Exception:
            record("Blocker",traceback.format_exc(limit=5))
        finally:
            try:
                record("Final remote refs",heads())
                assert_clean_workspace(WS,"main",rev)
                record("Postflight guard","PASS")
            except Exception:
                record("Postflight blocker",traceback.format_exc(limit=5))
                status=1
            record("Elapsed seconds",round(time.monotonic()-start,3))
    return status


if __name__=="__main__":
    raise SystemExit(main())
