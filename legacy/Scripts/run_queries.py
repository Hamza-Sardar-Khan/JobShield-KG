"""Run 10 submission SPARQL queries against asserted data plus clearly separate derived facts."""
from pathlib import Path
import csv, json, math
from collections import defaultdict
from rdflib import Graph, Namespace, RDF, RDFS, OWL, Literal, URIRef
from rdflib.namespace import XSD
ROOT=Path(__file__).resolve().parents[1]
JS=Namespace('https://jobshield.example.org/ontology#')
RES=Namespace('https://jobshield.example.org/resource/')
SC=Graph().parse(str(ROOT/'Ontology/jobshield_ontology.ttl'),format='turtle')
D=Graph().parse(str(ROOT/'RDF_Knowledge_Graph/jobshield_instances.ttl'),format='turtle')
G=SC+D
I=Graph()
for name,uri in [('js',JS),('res',RES),('rdfs',RDFS),('owl',OWL)]:I.bind(name,uri)

def add_derived(s,p,o):
    triple=(s,p,o)
    if triple not in G:I.add(triple)
# RDFS subproperties, subclass, OWL inverse, and property chain (educational materialization).
for occ,_,task in D.triples((None,JS.hasCoreTask,None)):
    add_derived(occ,JS.hasTask,task)
for task,_,_ in D.triples((None,RDF.type,JS.CoreTask)):
    add_derived(task,RDF.type,JS.Task)
for occ,_,task in (G+I).triples((None,JS.hasTask,None)):
    add_derived(task,JS.taskOfOccupation,occ)
for occ,_,skill in D.triples((None,JS.requiresSkill,None)):
    add_derived(skill,JS.neededByOccupation,occ)
for occ,_,task in (G+I).triples((None,JS.hasTask,None)):
    for _,_,skill in D.triples((task,JS.taskNeedsSkill,None)):
        add_derived(occ,JS.hasTaskSkill,skill)
for klass in [JS.EssentialSkill,JS.TransferableSkill,JS.TechnicalSkill]:
    for subject,_,_ in D.triples((None,RDF.type,klass)):
        add_derived(subject,RDF.type,JS.Skill)
for occ,_,_ in D.triples((None,RDF.type,JS.Occupation)):
    tasks=set(D.objects(occ,JS.hasCoreTask));hits=0
    for task in tasks:
        caps=list(D.objects(task,JS.hasCapability))
        if caps and any(next(iter(D.objects(c,JS.aiOverlap)),Literal(False)).toPython() for c in caps):hits+=1
    if not tasks:continue
    share=hits/len(tasks)
    # Threshold-based classification uses PROJECT RULE, not built-in OWL/RDFS.
    if hits:add_derived(occ,RDF.type,JS.ExposedOccupation)
    if share>0.60:add_derived(occ,RDF.type,JS.HighExposureOccupation)
    add_derived(occ,JS.exposureShare,Literal(round(share,6),datatype=XSD.decimal))
I.serialize(destination=str(ROOT/'RDF_Knowledge_Graph/jobshield_derived_facts.ttl'),format='turtle')
ALL=G+I
all_path=ROOT/'RDF_Knowledge_Graph/jobshield_reasoning_demo_all.ttl'
ALL.serialize(destination=str(all_path),format='turtle')
pre='''PREFIX js: <https://jobshield.example.org/ontology#>
PREFIX res: <https://jobshield.example.org/resource/>
PREFIX occ: <https://jobshield.example.org/resource/occupation/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
'''
queries={
'01_occupations_by_family':('List all occupations and their SOC families (basic graph pattern).','''SELECT ?occupation ?family ?socCode WHERE {
 ?occupation a js:Occupation ; rdfs:label ?title ; js:socCode ?socCode ; js:inFamily ?familyNode .
 ?familyNode rdfs:label ?family .
 BIND(?title AS ?occupation)
} ORDER BY ?family ?occupation'''),
'02_ai_exposed_core_tasks':('For Data Entry Keyers, which selected core tasks are linked to AI-overlap categories? (FILTER, multi-hop).','''SELECT ?taskLabel ?capabilityLabel WHERE {
 occ:43-9021.00 js:hasCoreTask ?task .
 ?task rdfs:label ?taskLabel ; js:hasCapability ?capability .
 ?capability rdfs:label ?capabilityLabel ; js:aiOverlap ?flag .
 FILTER(?flag = true)
} ORDER BY ?taskLabel'''),
'03_role_skills_optional':('Role skills and optional categories (OPTIONAL).','''SELECT ?occupation ?skillLabel ?categoryLabel WHERE {
 ?occ a js:Occupation ; rdfs:label ?occupation ; js:requiresSkill ?skill .
 ?skill rdfs:label ?skillLabel .
 OPTIONAL { ?skill js:hasSkillCategory ?cat . ?cat rdfs:label ?categoryLabel . }
} ORDER BY ?occupation ?skillLabel'''),
'04_core_exposure_counts':('AI overlap ratio using only sampled core tasks (aggregation with IF).','''SELECT ?occupation (COUNT(DISTINCT ?task) AS ?sampledCoreTasks)
 (SUM(IF(?flag = true, 1, 0)) AS ?overlappingCoreTasks)
 (ROUND(100 * SUM(IF(?flag = true, 1, 0)) / COUNT(DISTINCT ?task)) AS ?percentExposure)
WHERE {
 ?occ a js:Occupation ; rdfs:label ?occupation ; js:hasCoreTask ?task .
 ?task js:hasCapability ?capability .
 ?capability js:aiOverlap ?flag .
} GROUP BY ?occ ?occupation ORDER BY DESC(?percentExposure)'''),
'05_missing_skills_for_transition':('Skills needed for BI Analyst (a data-analyst proxy) that Data Entry Keyers lack (multi-hop, NOT EXISTS).','''SELECT DISTINCT ?missingSkill WHERE {
 occ:15-2051.01 js:requiresSkill ?skill .
 ?skill rdfs:label ?missingSkill .
 FILTER NOT EXISTS { occ:43-9021.00 js:requiresSkill ?skill }
} ORDER BY ?missingSkill'''),
'06_multihop_task_skill_occupation':('Data Entry -> selected Task -> required Skill -> another Occupation (4 nodes).','''SELECT DISTINCT ?taskLabel ?skillLabel ?otherOccupation WHERE {
 occ:43-9021.00 (js:hasCoreTask|js:hasTask) ?task .
 ?task rdfs:label ?taskLabel ; js:taskNeedsSkill ?skill .
 ?other js:requiresSkill ?skill ; rdfs:label ?otherOccupation .
 ?skill rdfs:label ?skillLabel .
 FILTER(?other != occ:43-9021.00)
} ORDER BY ?skillLabel ?otherOccupation LIMIT 40'''),
'07_family_average_exposure':('Mean sampled-core-task exposure share per occupation family (subselect, aggregation).','''SELECT ?family (ROUND(100 * AVG(?ratio)) AS ?averagePercentExposure)
WHERE {
 { SELECT ?occ (SUM(IF(?flag = true, 1, 0)) / COUNT(?task) AS ?ratio)
   WHERE { ?occ js:hasCoreTask ?task . ?task js:hasCapability ?cap . ?cap js:aiOverlap ?flag }
   GROUP BY ?occ }
 ?occ js:inFamily ?f . ?f rdfs:label ?family .
} GROUP BY ?family ORDER BY ?family'''),
'08_related_occupations_paths':('Which jobs are reachable from Data Entry Keyers via one or more curated related-occupation edges? (property path).','''SELECT DISTINCT ?occupation WHERE {
 occ:43-9021.00 js:relatedOccupation+ ?target .
 ?target rdfs:label ?occupation .
} ORDER BY ?occupation'''),
'09_inferred_reverse_task_ownership':('Infer taskOfOccupation via owl:inverseOf (requires GraphDB rules or derived triples file).','''SELECT ?taskLabel ?occupation WHERE {
 ?task js:taskOfOccupation ?occ ; rdfs:label ?taskLabel .
 ?occ rdfs:label ?occupation .
} ORDER BY ?occupation ?taskLabel LIMIT 20'''),
'10_inferred_high_exposure_jobs':('Occupations classified using >60% curated sampled-core-task overlap (derived facts file).','''SELECT ?occupation ?exposureShare WHERE {
 ?occ a js:HighExposureOccupation ; rdfs:label ?occupation ; js:exposureShare ?exposureShare .
 FILTER(?exposureShare > 0.60)
} ORDER BY DESC(?exposureShare) ?occupation'''),
'11_inferred_task_skill_chain':('Inferred hasTaskSkill via OWL property chain hasTask / taskNeedsSkill.','''SELECT DISTINCT ?occupation ?skill WHERE {
 ?occ js:hasTaskSkill ?s ; rdfs:label ?occupation .
 ?s rdfs:label ?skill .
} ORDER BY ?occupation ?skill LIMIT 50'''),
'12_inferred_subproperty':('Inferred hasTask from hasCoreTask using RDFS subPropertyOf.','''SELECT ?task WHERE {
 occ:43-9021.00 js:hasTask ?t .
 ?t rdfs:label ?task .
} ORDER BY ?task'''),
}
query_count=0;errs={}
for name,(explanation,q) in queries.items():
    txt='# '+explanation+'\n'+pre+q+'\n'
    (ROOT/'SPARQL_Queries'/f'{name}.rq').write_text(txt,encoding='utf-8')
    try:
        res=ALL.query(pre+q)
        fields=[str(v) for v in res.vars]
        rows=[{field:(str(record[i]) if record[i] is not None else '') for i,field in enumerate(fields)} for record in res]
        with (ROOT/'Results'/f'{name}.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
        query_count+=1
        print(f'{name}: {len(rows)} rows')
        if not rows:errs[name]='No results'
    except Exception as e:
        errs[name]=str(e);print(name,'ERROR',e)
# A separate post-processing result for the three least-exposed roles in each family.
summary=defaultdict(list)
for occ,_,family in D.triples((None,JS.inFamily,None)):
    title=str(next(iter(D.objects(occ,RDFS.label)),'')); ftitle=str(next(iter(D.objects(family,RDFS.label)),''))
    share=next(iter(I.objects(occ,JS.exposureShare)),None)
    if share is not None:summary[ftitle].append((title,float(share)))
with (ROOT/'Results'/'three_least_exposed_per_family.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f);w.writerow(['family','occupation','exposure_percent','rank_within_family'])
    for fam,occupations in sorted(summary.items()):
        for i,(title,score) in enumerate(sorted(occupations,key=lambda p:(p[1],p[0]))[:3],1):w.writerow([fam,title,round(score*100,2),i])

examples=[
 ('RDFS subproperty',str(RES['occupation/43-9021.00']),'hasCoreTask',str(RES['task/43-9021.00/01']),'hasCoreTask rdfs:subPropertyOf hasTask','hasTask',str(RES['task/43-9021.00/01'])),
 ('OWL inverse',str(RES['occupation/43-9021.00']),'hasTask',str(RES['task/43-9021.00/06']),'hasTask owl:inverseOf taskOfOccupation','taskOfOccupation',str(RES['occupation/43-9021.00'])),
 ('OWL property chain',str(RES['occupation/43-9021.00']),'hasCoreTask',str(RES['task/43-9021.00/01']),'hasTask o taskNeedsSkill -> hasTaskSkill','hasTaskSkill',str(RES['skill/data-accuracy'])),
 ('Threshold classification',str(RES['occupation/43-9021.00']),'sample core task exposure','4 of 5 core sample tasks overlap','if exposedCoreTasks/coreSampleTasks > 0.60','rdf:type',str(JS.HighExposureOccupation)),
]
md=['# Inference audit - JobShield KG','',
 'All examples below are inferred under the stated schema or project rule. They do **not** occur in the asserted instance graph.',
 'The `jobshield_derived_facts.ttl` file materializes results for reproducible SPARQL runs without relying on GraphDB inference settings. The OWL/RDFS schema examples can also be demonstrated using a suitable GraphDB reasoner.',
 '','## Example 1 - RDFS subproperty',
 '- Explicit: Data Entry Keyers `js:hasCoreTask` Task 43-9021.00/01.',
 '- Schema: `js:hasCoreTask rdfs:subPropertyOf js:hasTask`.',
 '- Inferred: Data Entry Keyers `js:hasTask` Task 43-9021.00/01.',
 '','## Example 2 - OWL inverse',
 '- Explicit: Data Entry Keyers `js:hasTask` Task 43-9021.00/06.',
 '- Schema: `js:hasTask owl:inverseOf js:taskOfOccupation`.',
 '- Inferred: Task 43-9021.00/06 `js:taskOfOccupation` Data Entry Keyers.',
 '','## Example 3 - OWL property chain',
 '- Explicit: Data Entry Keyers `js:hasCoreTask` Task 43-9021.00/01; that task `js:taskNeedsSkill` Data Accuracy.',
 '- Schema: `hasCoreTask subPropertyOf hasTask` and `hasTask o taskNeedsSkill -> hasTaskSkill`.',
 '- Inferred: Data Entry Keyers `js:hasTaskSkill` Data Accuracy.',
 '','## Example 4 - Custom project threshold rule',
 '- Explicit: 5 sampled tasks marked core for Data Entry Keyers; 4 link to capability categories marked `aiOverlap=true`.',
 '- Rule: `4 / 5 = 0.80 > 0.60` under the **project heuristic**, so label the occupation HighExposureOccupation.',
 '- Inferred: Data Entry Keyers `rdf:type js:HighExposureOccupation`.',
 '- Limitation: 0.80 is NOT a measured job-loss probability, and this is NOT an O*NET or Anthropic official exposure label.',
 '','## Validation','',
 f'- Asserted instance graph: {len(D)} triples. Ontology: {len(SC)} triples. Derived file: {len(I)} new triples.',
 '- Derived examples are checked in `Scripts/test_project.py` to ensure they are absent from asserted data.',
]
(ROOT/'Results'/'inference_examples.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
met=json.loads((ROOT/'Results'/'statistics.json').read_text());met.update({'derived_triples':len(I),'all_with_reasoning_triples':len(ALL),'successful_queries':query_count,'failed_or_empty_query_results':errs})
(ROOT/'Results'/'statistics.json').write_text(json.dumps(met,indent=2),encoding='utf-8')
print('all inferences',len(I),'errors',errs)
if errs:raise SystemExit('SPARQL checks failed: '+str(errs))
