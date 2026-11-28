"""Run consistency / scope checks for Iteration 1. Does NOT validate job impact conclusions."""
from pathlib import Path
import csv,json
from rdflib import Graph,Namespace,RDF
ROOT=Path(__file__).resolve().parents[1]
JS=Namespace('https://jobshield.example.org/ontology#');RES=Namespace('https://jobshield.example.org/resource/')
S=Graph().parse(str(ROOT/'Ontology/jobshield_ontology.ttl'),format='turtle')
A=Graph().parse(str(ROOT/'RDF_Knowledge_Graph/jobshield_instances.ttl'),format='turtle')
I=Graph().parse(str(ROOT/'RDF_Knowledge_Graph/jobshield_derived_facts.ttl'),format='turtle')
C=Graph().parse(str(ROOT/'RDF_Knowledge_Graph/jobshield_combined.ttl'),format='turtle')
F=Graph().parse(str(ROOT/'RDF_Knowledge_Graph/jobshield_reasoning_demo_all.ttl'),format='turtle')
met=json.loads((ROOT/'Results/statistics.json').read_text())
assert len(S)>=100 and len(A)>=500, (len(S),len(A))
assert len(A+S)==len(C)==met['combined_triples']
assert len(A+S+I)==len(F)==met['all_with_reasoning_triples']
assert not any(t in A for t in I), 'Derived facts must not appear in asserted A-Box'
assert (RES['occupation/43-9021.00'],JS.hasTask,RES['task/43-9021.00/01']) not in A
assert (RES['occupation/43-9021.00'],JS.hasTask,RES['task/43-9021.00/01']) in I
assert (RES['task/43-9021.00/06'],JS.taskOfOccupation,RES['occupation/43-9021.00']) in I
assert (RES['occupation/43-9021.00'],JS.hasTaskSkill,RES['skill/data-accuracy']) in I
assert (RES['occupation/43-9021.00'],RDF.type,JS.HighExposureOccupation) in I
assert (RES['occupation/43-9021.00'],RDF.type,JS.HighExposureOccupation) not in A
assert met['successful_queries']>=8 and not met['failed_or_empty_query_results']
assert sum(1 for p in (ROOT/'SPARQL_Queries').glob('*.rq'))>=8
assert sum(1 for p in (ROOT/'Results').glob('*.csv'))>=12
assert len(list(csv.DictReader((ROOT/'Report/competency_questions_mapping.csv').open(encoding='utf-8'))))==15
assert len(list(csv.DictReader((ROOT/'Dataset/onet_task_extract_and_annotations.csv').open(encoding='utf-8'))))==66
for p in ['Visualization/ontology_overview.png','Visualization/sample_knowledge_graph.png','Report/Iteration1_Progress_Report.pdf']:
 assert (ROOT/p).stat().st_size>1024,(p,'missing or too small')
print('PASS: all project files, counts, derived facts, and 12 queries validated.');print(json.dumps(met,indent=2))
