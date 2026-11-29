"""Gold answers assembled independently of the RDF retriever and generator."""
import csv
from collections import defaultdict
from fractions import Fraction
from jobshield.graph import BASE

def read(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))

def cases():
    data,results = BASE/"Dataset", BASE/"Results"
    occs = {r["soc_code"]:r for r in read(data/"onet_occupation_extract.csv")}
    tasks = read(data/"onet_task_extract_and_annotations.csv")
    required = defaultdict(set)
    for row in read(data/"curated_role_skill_map.csv"):
        required[row["soc_code"]].add(row["skill"])
    source,target = "43-9021.00","15-2051.01"
    selected = [r for r in tasks if r["soc_code"]==source]
    def skillset(row): return set(row["task_skills"].split(" | "))
    source_task_skills = set().union(*(skillset(r) for r in selected))
    bridges = source_task_skills & required[target]
    by_role = defaultdict(list)
    for row in tasks:
        if row["core_in_sample"]=="true":
            by_role[row["soc_code"]].append(row["ai_overlap"]=="true")
    share = {k:Fraction(sum(v),len(v)) for k,v in by_role.items()}
    families = defaultdict(list)
    for k,rec in occs.items():
        families[rec["family"]].append((share[k],rec["occupation"]))
    cap_tasks = [r for r in selected if r["core_in_sample"]=="true" and r["capability"]=="Data Processing"]
    gold = {
        1:{s:[r["task_statement"] for r in selected if s in skillset(r)] for s in sorted(bridges)},
        2:{occs[k]["occupation"]:f"{sum(by_role[k])}/{len(by_role[k])}" for k in sorted(share) if share[k]>Fraction(3,5)},
        3:{name:{"mean_percent":round(float(100*sum(x[0] for x in rows)/len(rows)),2),
                 "lowest":[x[1] for x in sorted(rows)[:3]]} for name,rows in sorted(families.items())},
        4:sorted(occs[k]["occupation"] for k in required if k!=source and required[k]&source_task_skills),
        5:[r["occupation"] for r in read(results/"08_related_occupations_paths.csv")],
        6:{r["task_statement"]:sorted(skillset(r)) for r in cap_tasks},
        7:[r["task_local_id"] for r in selected if r["core_in_sample"]=="true"],
        8:[r["task_local_id"] for r in selected],
        9:sorted(source_task_skills),12:sorted(required[target]-required[source])}
    out=[]
    for r in read(BASE/"Report/competency_questions_mapping.csv"):
        n=int(r["CQ"])
        if n not in gold: continue
        q=r["competency_question"]
        if n in {6,7,8,9}: q+=" Scope: Data Entry Keyers."
        if n==6: q+=" Use the exact Data Processing category."
        out.append({"cq":f"CQ{n:02}","question":q,"expected":gold[n]})
    return out
