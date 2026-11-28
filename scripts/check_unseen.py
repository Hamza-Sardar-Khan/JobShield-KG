"""Generate fresh supported questions from CSV role profiles and independently check retrieval."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from evaluation.gold import read
from jobshield.graph import BASE, ROOT, KnowledgeGraph
from jobshield.retrieval import fetch
from jobshield.llm import LocalModel, MODEL, SETTINGS


def questions():
    roles = read(BASE/"Dataset/onet_occupation_extract.csv")
    required = read(BASE/"Dataset/curated_role_skill_map.csv")
    tasks = read(BASE/"Dataset/onet_task_extract_and_annotations.csv")
    selected_codes = ("27-3042.00", "15-1252.00", "13-1071.00")
    result = []
    for code in selected_codes:
        name = next(r["occupation"] for r in roles if r["soc_code"]==code)
        expected = sorted(r["skill"] for r in required if r["soc_code"]==code)
        result.append(dict(question=f"List the skills required by {name}.", expected=expected, intent="skills"))
    # These questions use different profiles from the benchmark's source-target pair.
    first,second = "Technical Writers", "Software Developers"
    codes = {r["occupation"]:r["soc_code"] for r in roles}
    a = {r["skill"] for r in required if r["soc_code"]==codes[first]}
    b = {r["skill"] for r in required if r["soc_code"]==codes[second]}
    result.append(dict(question=f"Which skills are required by {second} but not by {first}?",
                       expected=sorted(b-a), intent="gap"))
    task = next(r for r in tasks if r["soc_code"]=="27-3042.00" and r["task_local_id"].endswith("-02"))
    result.append(dict(question="What source supports task 2 for Technical Writers?",
                       expected=dict(task=task["task_statement"],url="https://www.onetonline.org/link/details/27-3042.00",
                                     annotation="project-curated"), intent="source"))
    for question in ("What will Software Developers earn in 2027?",
                     "What is the exposure of Astronauts?",
                     "Which skills are missing for Astronauts compared with Technical Writers?"):
        result.append(dict(question=question,expected="abstain",intent=""))
    return result


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    if args.out.exists():
        cli.error("Choose a new path to retain the earlier run.")
    kg,model = KnowledgeGraph(),LocalModel()
    run=dict(model=MODEL,settings=SETTINGS,cases=[])
    for case in questions():
        evidence=fetch(kg,case["question"])
        record={**case,"retrieved":asdict(evidence)}
        if evidence.reason:
            record["answer"]=evidence.reason
            record["generation_skipped"]=True
            if case["expected"]!="abstain":
                raise ValueError(record)
        else:
            if case["expected"]=="abstain":
                raise ValueError("Unsupported request reached generation.")
            if evidence.intent!=case["intent"]:
                raise ValueError("Wrong query intent.")
            if case["intent"]=="skills":
                assert sorted(r["fact"] for r in evidence.rows)==case["expected"]
            if case["intent"]=="gap":
                fact=evidence.rows[0]["fact"]
                assert all(s in fact for s in case["expected"]) and f"({len(case['expected'])})" in fact
            record["generation"]=model.generate(case["question"],evidence)
        run["cases"].append(record)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.with_suffix(".partial.json").write_text(json.dumps(run,ensure_ascii=False,indent=2),encoding="utf-8")
        print(case["question"],flush=True)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(run,ensure_ascii=False,indent=2),encoding="utf-8")
    args.out.with_suffix(".partial.json").unlink(missing_ok=True)

if __name__=="__main__":
    main()
