"""Run all 20 real responses, saving a self-contained audit only when complete."""
import argparse
import json
import platform
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from importlib.metadata import version
from evaluation.gold import cases
from jobshield.graph import ROOT, KnowledgeGraph
from jobshield.retrieval import fetch
from jobshield.llm import LocalModel, MODEL, SHA256, REVISION, SETTINGS

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path,required=True,help="A new JSON file for this run.")
    args=cli.parse_args()
    args.out = args.out.resolve()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists(): cli.error("Choose a new path to preserve the previous recorded run.")
    graph,model=KnowledgeGraph(),LocalModel()
    run=dict(start_utc=datetime.now(timezone.utc).isoformat(),model=MODEL,model_sha256=SHA256,
             revision=REVISION,template="chatml",context_tokens=8192,threads=model.threads,settings=SETTINGS,
             runtime={k:version(k) for k in ("llama-cpp-python","rdflib","streamlit")},python=platform.python_version(),cases=[])
    for i,case in enumerate(cases()):
        evidence=fetch(graph,case["question"])
        if evidence.reason: raise ValueError((case["cq"],evidence.reason))
        order=["A","B"] if i%2==0 else ["B","A"]
        record={**case,"condition_order":order,"retrieved":asdict(evidence)}
        for arm in order:
            record[arm]=model.generate(case["question"],evidence if arm=="B" else None)
            print(case["cq"],arm,record[arm]["seconds"],"s",flush=True)
        run["cases"].append(record)
        checkpoint=args.out.with_suffix(".partial.json")
        checkpoint.write_text(json.dumps(run,ensure_ascii=False,indent=2),encoding="utf-8")
    run["finish_utc"]=datetime.now(timezone.utc).isoformat()
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=args.out.parent,delete=False) as f:
        json.dump(run,f,ensure_ascii=False,indent=2)
    Path(f.name).replace(args.out)
    args.out.with_suffix(".partial.json").unlink(missing_ok=True)

if __name__=="__main__":
    main()
