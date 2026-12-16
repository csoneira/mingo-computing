"""P077: retire the final two integrated topic branches, exact-tip deletion only."""
import json
import os
from pathlib import Path
import subprocess
import time
import traceback
from workspace_guard import assert_clean_workspace

REPO=Path(__file__).resolve().parents[3]
WS=REPO.parents[1]
RUN=WS/"development/scratch/P077/run_001"
TIPS={"fix/step1-operational-validation":"830736c08c3c5db1bf2c565cc9b9e92316306128",
      "study/angular-efficiency-fit":"ea034277279970330c5e98e51ef116803eb8452c"}

def git(*args,ok=(0,)):
    result=subprocess.run(["git","-C",str(REPO),*args],capture_output=True,timeout=45,
        env=dict(os.environ,GIT_OPTIONAL_LOCKS="0"))
    if result.returncode not in ok:
        raise RuntimeError("Git "+args[0]+" failed: exit "+str(result.returncode))
    return result.stdout.decode().strip(),result.returncode

def heads():
    out,_=git("ls-remote","--heads","origin")
    return {ref:sha for sha,ref in (line.split() for line in out.splitlines())}

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    status=1
    rev=git("rev-parse","HEAD")[0]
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
            expected={"refs/heads/main":rev,**{"refs/heads/"+name:sha for name,sha in TIPS.items()}}
            if before!=expected:
                raise RuntimeError("Remote branch set or exact tips differ; preserve and review")
            for name,sha in TIPS.items():
                git("merge-base","--is-ancestor",sha,rev)
            record("Verified integrated tips",TIPS)
            git("push","--atomic",
                *["--force-with-lease=refs/heads/"+name+":"+sha for name,sha in TIPS.items()],
                "origin",*[":refs/heads/"+name for name in TIPS])
            after=heads()
            if after!={"refs/heads/main":rev}:
                raise RuntimeError("Unexpected branch set after authorized deletion")
            record("Remote branch retirement",dict(removed=list(TIPS),remaining=sorted(after),main_unchanged=True))
            retained=[]
            for name in TIPS:
                for prefix in ("refs/heads/","refs/remotes/origin/"):
                    ref=prefix+name
                    sha,rc=git("show-ref","--verify","--hash",ref,ok=(0,1,128))
                    if rc!=0:
                        continue
                    _,rc=git("merge-base","--is-ancestor",sha,rev,ok=(0,1))
                    if rc==1:
                        retained.append(ref)
                        continue
                    git("update-ref","-d",ref,sha)
                    record("Removed integrated local ref",ref)
            record("Unique local refs preserved",retained)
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
