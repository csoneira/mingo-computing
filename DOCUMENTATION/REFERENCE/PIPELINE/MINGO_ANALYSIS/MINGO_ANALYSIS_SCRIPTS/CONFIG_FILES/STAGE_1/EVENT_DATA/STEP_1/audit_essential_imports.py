#!/usr/bin/env python3
"""Read-only static import inventory for the essential reconstruction.

This is a candidate inventory, not proof of dead code. Dynamic imports,
runtime path mutations and external callers require separate review.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
from collections import defaultdict

NAMES=("script_0_acq_to_raw","script_1_raw_to_clean","script_2_clean_to_cal",
       "script_3_cal_to_list","script_4_list_to_fit")


def inventory(repo):
    repo=repo.resolve()
    scripts=repo/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS"
    step=scripts/"STAGES/STAGE_1/EVENT_DATA/STEP_1"
    roots=[step/"COIN_TRIGGER"/f"TASK_{i}"/f"{name}.py" for i,name in enumerate(NAMES)]
    roots.append(step/"guide_essential.py")
    shared=scripts/"SUPPORT/SHARED_CODE"
    pending=list(roots)
    seen={}
    bodies=defaultdict(list)
    while pending:
        path=pending.pop().resolve()
        if path in seen:
            continue
        source=path.read_text(encoding="utf-8")
        tree=ast.parse(source,filename=str(path))
        names={n.id for n in ast.walk(tree) if isinstance(n,ast.Name)}
        dependencies=set()
        unresolved=set()
        unused=[]
        dynamic=[]
        functions=[]
        for node in ast.walk(tree):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                functions.append({"name":node.name,"line":node.lineno,
                    "lines":node.end_lineno-node.lineno+1})
                body=list(node.body)
                if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):
                    body=body[1:]
                if len(body)>1:
                    key=hashlib.sha256(ast.dump(ast.Module(body=body,type_ignores=[]),include_attributes=False).encode()).hexdigest()
                    bodies[key].append(f"{path.relative_to(repo)}:{node.name}:{node.lineno}")
            if isinstance(node,ast.Call):
                f=node.func
                if isinstance(f,ast.Name) and f.id in ("__import__","exec","eval"):
                    dynamic.append(node.lineno)
                if isinstance(f,ast.Attribute) and f.attr in ("import_module","spec_from_file_location","exec_module"):
                    dynamic.append(node.lineno)
            if not isinstance(node,(ast.Import,ast.ImportFrom)):
                continue
            modules=[]
            if isinstance(node,ast.Import):
                modules=[(a.name,0) for a in node.names]
            else:
                modules=[(node.module or "",node.level)]
                if not node.module:
                    modules.extend((a.name,node.level) for a in node.names)
            for alias in node.names:
                local=alias.asname or (alias.name.split(".")[0] if isinstance(node,ast.Import) else alias.name)
                if local not in names and local!="*" and getattr(node,"module",None)!="__future__":
                    unused.append({"name":local,"line":node.lineno})
            for mod,level in modules:
                suffix=Path(*mod.split(".")) if mod else Path(".")
                if level:
                    bases=[path.parent.parents[level-2] if level>1 else path.parent]
                else:
                    bases=[repo,path.parent,shared]
                found=False
                for directory in bases:
                    candidate=directory/suffix
                    files=(candidate.with_suffix(".py"),candidate/"__init__.py") if mod else (candidate/"__init__.py",)
                    for f in files:
                        if f.is_file() and repo in f.resolve().parents:
                            dependencies.add(f.resolve())
                            found=True
                            break
                    if found:
                        break
                if not found and mod:
                    unresolved.add("."*level+mod)
        seen[path]={"lines":len(source.splitlines()),"functions":functions,
            "imports":[str(p.relative_to(repo)) for p in sorted(dependencies)],
            "external_or_unresolved_imports":sorted(unresolved),
            "potential_unused_imports":unused,"dynamic_import_or_exec_lines":dynamic}
        pending.extend(sorted(dependencies))
    return {"entrypoints":[str(p.relative_to(repo)) for p in roots],
        "total_unique_module_lines":sum(v["lines"] for v in seen.values()),
        "modules":{str(p.relative_to(repo)):v for p,v in sorted(seen.items())},
        "identical_function_body_candidates":[v for v in bodies.values() if len(v)>1],
        "limitations":"Static candidate closure only; unused-import findings may be reexports or dynamic uses. Identical bodies are not necessarily interchangeable; do not delete based on this report alone."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(inventory(args.repo),f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
