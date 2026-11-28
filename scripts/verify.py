"""Check the frozen snapshot, typed paths, reachability, gap sets and all 12 original queries."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from rdflib import Graph, RDF, RDFS, OWL
from rdflib.compare import isomorphic
from evaluation.gold import read
from jobshield.graph import BASE, ROOT, JS, KnowledgeGraph
from jobshield.retrieval import fetch

def sha(data): return hashlib.sha256(data).hexdigest()

def verify(out):
    kg=KnowledgeGraph()
    out.mkdir(parents=True,exist_ok=True)
    checks={}
    def check(name,condition):
        if not condition: raise AssertionError(name)
        checks[name]=True
    manifest=(ROOT/"evidence/iteration1-sha256.txt").read_text().splitlines()
    check("archive_members_sha256",all(sha((BASE/f).read_bytes())==h for h,f in (v.split("  ",1) for v in manifest)))
    check("byte_inventory",set(str(f.relative_to(BASE)).replace(chr(92),"/") for f in BASE.rglob("*") if f.is_file())=={v.split("  ",1)[1] for v in manifest})
    files=BASE/"RDF_Knowledge_Graph"
    check("frozen_asserted_union",isomorphic(kg.asserted,Graph().parse(files/"jobshield_combined.ttl")))
    check("frozen_materialized_union",isomorphic(kg.all,Graph().parse(files/"jobshield_reasoning_demo_all.ttl")))
    check("disjoint_asserted_and_derived",all(t not in kg.asserted for t in kg.derived))
    counts=dict(schema=len(kg.schema),instances=len(kg.instances),asserted=len(kg.asserted),derived=len(kg.derived),
                union=len(kg.all),occupations=len(kg.roles),core_tasks=len(set(kg.instances.subjects(RDF.type,JS.CoreTask))))
    check("baseline_counts",list(counts.values())==[186,1190,1376,344,1720,11,38])
    archive_queries=[]
    csvout=out/"queries"; csvout.mkdir(exist_ok=True)
    for f in sorted((BASE/"SPARQL_Queries").glob("*.rq")):
        res=kg.all.query(f.read_text())
        header=list(map(str,res.vars))
        data=[tuple(str(x) if x is not None else "" for x in r) for r in res]
        with (csvout/(f.stem+".csv")).open("w",encoding="utf-8",newline="") as file:
            w=csv.writer(file);w.writerow(header);w.writerows(data)
        with (BASE/"Results"/(f.stem+".csv")).open(encoding="utf-8-sig",newline="") as file:
            reader=csv.reader(file); old_header=next(reader);old=[tuple(v) for v in reader]
        check(f.stem+"_shape",header==old_header and len(old)==len(data) and bool(data))
        same=Counter(old)==Counter(data)
        if not same:
            # Original Q06 LIMIT 40 can cut through an ordering tie. Allow only differences in the boundary key.
            if f.name.startswith("06_"):
                boundary=(data[-1][1],data[-1][2])
                delta=(Counter(data)-Counter(old))+(Counter(old)-Counter(data))
                check("q06_boundary_only",all((r[1],r[2])==boundary for r in delta))
            else: raise AssertionError(f"Different content in {f.name}: {list((Counter(data)-Counter(old)).items())[:2]}")
        archive_queries.append(dict(file=f.name,rows=len(data),archived_multiset_equal=same))
    bindings=(ROOT/"queries/transition_witnesses.rq").read_text()
    sparql_witnesses={(r.start,r.task,r.skill,r.target) for r in kg.all.query(bindings)}
    walked={(a,t,s,b) for a in kg.roles for t,s,b,proof in kg.bridges(a)}
    check("all_three_edge_witnesses_equal_unlimited_sparql",walked==sparql_witnesses)
    roles=kg.roles
    cap=len(roles)+1
    dist={(a,b):(0 if a==b else 1 if (a,JS.relatedOccupation,b) in kg.instances else cap) for a in roles for b in roles}
    for k in roles:
        for i in roles:
            for j in roles:
                dist[i,j]=min(dist[i,j],dist[i,k]+dist[k,j])
    rolemap={r["soc_code"]:set() for r in read(BASE/"Dataset/onet_occupation_extract.csv")}
    for r in read(BASE/"Dataset/curated_role_skill_map.csv"):
        rolemap[r["soc_code"]].add(r["skill"])
    taskmap={code:set() for code in rolemap}
    for r in read(BASE/"Dataset/onet_task_extract_and_annotations.csv"):
        taskmap[r["soc_code"]].update(r["task_skills"].split(" | "))
    reachable=0; pair_count=0
    paired_rows=[]
    for start in roles:
        code_a=str(kg.all.value(start,JS.socCode))
        paths=kg.routes(start)
        rq='PREFIX js: <'+str(JS)+'> SELECT DISTINCT ?b WHERE {?a js:relatedOccupation+ ?b FILTER(?b != ?a)}'
        check("sparql_reachability_"+code_a,{r.b for r in kg.all.query(rq,initBindings={"a":start})}==set(paths))
        ranks=kg.ranking(start)
        check("rank_members_"+code_a,{r["target"] for r in ranks}=={kg.label(x) for x in paths})
        for target in roles:
            if start==target: continue
            pair_count+=1
            code_b=str(kg.all.value(target,JS.socCode))
            path=paths.get(target)
            d=dist[start,target]
            if path:
                reachable+=1
                assert len(path)-1==d and all((a,JS.relatedOccupation,b) in kg.instances for a,b in zip(path,path[1:]))
            else: assert d==cap
            gaps=sorted(map(kg.label,kg.required(target)-kg.required(start)))
            assert gaps==sorted(rolemap[code_b]-rolemap[code_a])
            bridges=sorted({kg.label(sk) for _,sk,_,_ in kg.bridges(start,target)})
            assert bridges==sorted(taskmap[code_a]&rolemap[code_b])
            paired_rows.append(dict(source=kg.label(start),target=kg.label(target),hops=d if path else None,
                                    shortest_path=list(map(kg.label,path or [])),bridge_skills=bridges,missing=gaps))
    checks["pair_distances_floyd_warshall_and_csv_sets"]=True
    entry=next(r for r in roles if str(kg.all.value(r,JS.socCode))=="43-9021.00")
    t1,t6=kg.tasks(entry)[0],kg.tasks(entry)[5]
    skill=next(s for s in kg.objects(t1,JS.taskNeedsSkill) if kg.label(s)=="Data Accuracy")
    for i,tr in enumerate([(entry,JS.hasTask,t1),(t6,JS.taskOfOccupation,entry),(entry,JS.hasTaskSkill,skill),(entry,RDF.type,JS.HighExposureOccupation)]):
        check(f"inference_{i+1}_new",tr in kg.derived and tr not in kg.asserted)
    check("abstention",bool(fetch(kg,"What salary will Data Entry Keyers earn next year?").reason))
    check("unseen_role_binding",bool(fetch(kg,"Which skills do Technical Writers require?").rows))
    thresholds={kg.label(r):kg.exposure(r)[:2] for r in roles}
    check("threshold_class_extension",set(kg.derived.subjects(RDF.type,JS.HighExposureOccupation))==
          {r for r in roles if (lambda hn:hn[0]*5>3*hn[1])(kg.exposure(r)[:2])})
    summary=dict(snapshot_files=len(manifest),counts=counts,typed_path_witnesses=len(walked),
                 ordered_distinct_pairs=pair_count,reachable_pairs=reachable,unreachable_pairs=pair_count-reachable,
                 exposure_counts=thresholds,queries=archive_queries,checks=checks)
    (out/"validation.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    (out/"ordered_pairs.json").write_text(json.dumps(paired_rows,indent=2),encoding="utf-8")
    (out/"transition_example.json").write_text(json.dumps(kg.ranking(entry),ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"{len(manifest)} files verified; {len(archive_queries)} queries; {len(walked)} witnesses; {pair_count} ordered pairs; {reachable} reachable.")

if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--out",type=Path,default=ROOT/"build/validation")
    verify(cli.parse_args().out)
