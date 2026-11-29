from pathlib import Path
from html import escape, unescape
import csv,json,zipfile,re
from graphviz import Digraph
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'Dataset'; R=ROOT/'Results'; V=ROOT/'Visualization'; REP=ROOT/'Report'
met=json.loads((R/'statistics.json').read_text(encoding='utf-8'))

# CQ table: 15 questions, multiple categories; map to schema paths and sample query IDs.
CQS=[
(1,'Multi-hop / LLM difficult','What task-specific skills explain the transition from Data Entry Keyers to a Business Intelligence Analyst (Data Analyst proxy)?','Occupation -> hasTask -> Task -> taskNeedsSkill -> Skill -> requiresSkill^-1 -> Occupation','CQ 05, CQ 06'),
(2,'Inference','Which occupations are HighExposure when more than 60% of sampled core tasks have a curated AI-overlap category?','Occupation -> hasCoreTask -> Task -> hasCapability -> AICapability.aiOverlap; threshold rule','CQ 04, CQ 10'),
(3,'Aggregation / filtering','What is the mean sampled-core-task exposure by occupation family, and which three roles per family have the lowest shares?','Occupation -> inFamily -> Family; COUNT/SUM/AVG; rank ascending','CQ 07, three_least_exposed_per_family.csv'),
(4,'Multi-hop','Which other occupations require skills associated with Data Entry Keyers tasks?','Occupation -> hasTask -> Task -> taskNeedsSkill -> Skill <- requiresSkill <- Occupation','CQ 06'),
(5,'Multi-hop','Which occupations can be reached by one or more related-occupation links starting at Data Entry Keyers?','Occupation -> relatedOccupation+ -> Occupation','CQ 08'),
(6,'Multi-hop','For a role, which core tasks involve data-processing capabilities and which skills support those tasks?','Occupation -> hasCoreTask -> Task -> hasCapability; Task -> taskNeedsSkill','CQ 02 and CQ 06'),
(7,'Inference','Which occupation-to-task membership links are inferred from hasCoreTask subproperty semantics?','hasCoreTask rdfs:subPropertyOf hasTask','CQ 12'),
(8,'Inference','Which task-to-occupation links emerge from the inverse relationship?','hasTask owl:inverseOf taskOfOccupation','CQ 09'),
(9,'Inference / multi-hop','Which occupation skills can be inferred by chaining occupation tasks with task-skill links?','hasTask o taskNeedsSkill -> hasTaskSkill','CQ 11'),
(10,'Aggregation / filtering','What are the overlapping and total sampled core tasks for each role, ranked by overlap share?','Occupation -> hasCoreTask -> Task -> hasCapability -> AICapability; COUNT, SUM, ORDER BY','CQ 04'),
(11,'LLM difficult / provenance','Which exact source URL supports the displayed occupational task, and is its AI annotation original or curated?','Task -> evidencedBy -> EvidenceSource; Task -> hasAssessment -> ExposureAssessment','Source URLs in Dataset; additional SPARQL'),
(12,'Filtering','Which skills are required by Business Intelligence Analysts but not by Data Entry Keyers?','Occupation -> requiresSkill -> Skill; FILTER NOT EXISTS','CQ 05'),
(13,'Multi-hop','Which occupations depend on tasks requiring skills grouped under analytical or technical skill categories?','Occupation -> hasTask -> Task -> taskNeedsSkill -> Skill -> hasSkillCategory -> SkillCategory','CQ 06 plus category traversal'),
(14,'LLM difficult','Exactly which occupations have an 80% overlap under the current finite curated core-task sample?','Occupation -> hasCoreTask -> hasCapability; aggregation and equality filter','CQ 04'),
(15,'Multi-hop / skill hierarchy','What is the parent class of each essential, transferable or technical skill type?','EssentialSkill/TechnicalSkill/TransferableSkill rdfs:subClassOf+ Skill','Ontology; SPARQL property path'),
]
with (REP/'competency_questions_mapping.csv').open('w',newline='',encoding='utf-8') as f:
 w=csv.writer(f);w.writerow(['CQ','category','competency_question','graph_path_or_rule','related_working_query']);w.writerows(CQS)
lines=['# JobShield KG - 15 Competency Questions and CQ-to-KG Mapping','',
 'Scope: Iteration 1 uses a sample of 11 occupations, not the full proposed 30-60. All exposure calculations are project-curated capability overlap for sampled core tasks, not a measured probability of automation.','',
 '| CQ | Category | Question | Model / query mapping |','|---|---|---|---|']
for no,cat,q,path,query in CQS:
 lines.append(f'| {no:02d} | {cat} | {q} | `{path}`; {query} |')
(REP/'competency_questions_mapping.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

# Two actual graph visualizations, clear legend for explicit vs curated vs inferred.
dot=Digraph('KG','JobShield Sample Graph',format='png')
dot.attr(rankdir='LR',splines='true',bgcolor='white',nodesep='0.50',ranksep='0.70')
dot.attr('node',style='filled',fontname='DejaVu Sans',fontsize='10',penwidth='1.0')
node_style={'occupation':('#DCEBFE','#2159A2'),'task':('#E4F5EC','#23794B'),'skill':('#FFF2D5','#A56A18'),'cap':('#F4E8FD','#7446A2')}
def node(code,label,kind):
 fill,border=node_style[kind];dot.node(code,label,shape='box' if kind in ('occupation','cap') else 'ellipse',fillcolor=fill,color=border)
def edge(a,b,label,style='solid'):
 dot.edge(a,b,label=label,color='#64748B',fontcolor='#475569',fontsize='8',style=style)
node('DE','Data Entry Keyers\n43-9021.00','occupation');node('BI','Business Intelligence\nAnalysts 15-2051.01','occupation')
node('T1','Locate and correct\ndata entry errors','task');node('T2','Compile and verify\ndata accuracy','task')
node('C1','Data Validation\nAI overlap: Yes*','cap')
node('S1','Data Accuracy','skill');node('S2','Monitoring','skill');node('S3','SQL','skill');node('S4','Data Visualization','skill')
edge('DE','T1','hasCoreTask');edge('DE','T2','hasCoreTask');edge('T1','C1','hasCapability*');edge('T1','S1','taskNeedsSkill*');edge('T1','S2','taskNeedsSkill*');edge('DE','S1','requiresSkill*');edge('DE','S2','requiresSkill*');edge('BI','S3','requiresSkill*');edge('BI','S4','requiresSkill*');edge('DE','BI','relatedOccupation*')
dot.attr(label='* Project-curated relation or assessment. Task text comes from O*NET OnLine (31.0).',labelloc='b',fontname='DejaVu Sans',fontsize='10')
dot.render(str(V/'sample_knowledge_graph'),cleanup=True)
# SVG editable version
dot.format='svg';dot.render(str(V/'sample_knowledge_graph'),cleanup=True)

ont=Digraph('Ontology','JobShield Classes',format='png');ont.attr(rankdir='TB',bgcolor='white',nodesep='0.22',ranksep='0.40')
ont.attr('node',shape='box',style='rounded,filled',fillcolor='#E7F0FF',color='#3766AB',fontname='DejaVu Sans',fontsize='10')
for name in ['Occupation','ExposedOccupation','HighExposureOccupation','Task','CoreTask','Skill','EssentialSkill','TechnicalSkill','TransferableSkill','OccupationFamily','AICapability','EvidenceSource','ExposureAssessment','SkillCategory','TransitionRoute','WorkContext']:
 ont.node(name)
for a,b in [('HighExposureOccupation','ExposedOccupation'),('ExposedOccupation','Occupation'),('CoreTask','Task'),('EssentialSkill','Skill'),('TechnicalSkill','Skill'),('TransferableSkill','Skill')]:
 ont.edge(a,b,label='subClassOf',color='#23794B',fontcolor='#23794B',fontsize='8')
for a,b,lab in [('Occupation','Task','hasTask'),('Occupation','Skill','requiresSkill'),('Task','Skill','taskNeedsSkill'),('Task','AICapability','hasCapability'),('Occupation','OccupationFamily','inFamily'),('Task','EvidenceSource','evidencedBy'),('Task','ExposureAssessment','hasAssessment'),('Skill','SkillCategory','hasSkillCategory')]:ont.edge(a,b,label=lab,color='#667085',fontsize='8')
ont.render(str(V/'ontology_overview'),cleanup=True);ont.format='svg';ont.render(str(V/'ontology_overview'),cleanup=True)

# Accurate README, including required local activity and provenance.
readme=f'''# JobShield KG - AI3001 Iteration 1 (15 November 2026)

**Team:** krr-51-jobshield_kg (approved topic)  
**Members:** Afnan Bin Qamar Abbasi (24I-3139); Hamza Sardar Khan (24I-0089)  
**Section / domain:** AI-C / Career & Skills  
**Project:** JobShield KG: Explaining Occupational AI Exposure and Skill Transition Paths with a Knowledge Graph

## Current output and limitations

- **11 occupations**, **66** O*NET task statements, **28** skills, **12** capability categories.
- **{met['ontology_triples']} schema triples**, **{met['instance_triples']} asserted instance triples**, **{met['combined_triples']} combined unique triples** (over 500).
- **{met['derived_triples']} additional derived triples** in `jobshield_derived_facts.ttl`, separate from asserted data.
- **12 runnable SPARQL SELECT queries** with corresponding local results CSVs.
- **15 competency questions**, including multi-hop, inference, aggregation, and KG-specific provenance.
- Two graph diagrams (PNG + SVG), a report, tests, and source data extracts.

**Very important research honesty:** This is an Iteration 1 *curated classroom demonstration*, **not** a validated occupational AI exposure measure. O*NET provides the occupation/task statements. The project team created the core-sample flags, skill-to-task links, capability mappings, skills for demo transition scenarios, and the AI-overlap TRUE/FALSE rubric. The percentage measures the proportion of **selected sampled core tasks** tagged under that rubric; it does not estimate job loss or actual task automation. The final project should add Anthropic Economic Index / GPTs-are-GPTs aligned labels only once validated, and scale from 11 to the proposed 30-60 occupations.

## Folder structure

- `Dataset/`: O*NET occupation/task extracts, source links, curated skill relations and AI rubric.
- `Ontology/`: RDF/OWL ontology (T-Box), readable in Protégé.
- `RDF_Knowledge_Graph/`: asserted instance data (A-Box), combined asserted KG, separate derived facts.
- `SPARQL_Queries/`: 12 portable `.rq` SPARQL SELECT files.
- `Results/`: actual query outputs CSV, example inference explanation, graph statistics.
- `Visualization/`: 2 overview diagrams (PNG/SVG).
- `Report/`: 15 CQs with mapping and Iteration 1 progress report.
- `Scripts/`: source Python scripts for rebuilding and validating.

## How to reproduce the RDF graph on Windows

1. Install Python 3.10+ and run `pip install -r requirements.txt`.
2. Open a terminal in this extracted folder.
3. Run `python Scripts/build_graph.py`.
4. Run `python Scripts/run_queries.py`.
5. Run `python Scripts/test_project.py`.
6. Inspect `Results/statistics.json` and the CSVs.

The generated `.ttl` files are already included, so no rerun is required simply to import the submitted project.

## Import into Protégé

1. Start Protégé, choose **File > Open**, and open `Ontology/jobshield_ontology.ttl`.
2. Explore **Classes**, **Object Properties**, **Data Properties**, `rdfs:subClassOf`, `owl:inverseOf`, `owl:propertyChainAxiom`, and the restriction on `CoreTask`.
3. To see instances in the same ontology, open `RDF_Knowledge_Graph/jobshield_combined.ttl` as an additional file (or directly open it in a new window).
4. Capture screenshots of the class hierarchy and property relationships for the viva. This local UI action is not claimed as completed here.

## Import into GraphDB (Workbench)

1. Run GraphDB and open <http://localhost:7200> (normal local default).
2. In **Setup > Repositories**, create a repository named `jobshield_iteration1`. Select an appropriate RDFS/OWL ruleset if available.
3. Make this repository active. Open **Import > User data > Upload RDF files**.
4. Upload **only** `RDF_Knowledge_Graph/jobshield_reasoning_demo_all.ttl` for **matching all provided query results** without depending on a particular ruleset. Do not also upload `jobshield_combined.ttl` to this same repository, since it duplicates existing assertions (the store usually deduplicates but it complicates comparisons).
5. Open **SPARQL** and paste any of the `.rq` query files (e.g. `04_core_exposure_counts.rq`, `10_inferred_high_exposure_jobs.rq`). Run each query.
6. Run `SELECT (COUNT(*) AS ?triples) WHERE {{ ?s ?p ?o }}` to check repository statements. Count may exceed {met['combined_triples']} if inference is active, or be {met['all_with_reasoning_triples']} for an explicit-only store.
7. Explore the graph using GraphDB visualization and take **actual screenshots**.

**For a genuine inference before/after demo:** create a SECOND empty repository and import **only** `jobshield_combined.ttl`. Compare the `09/11/12` queries with and without a GraphDB reasoner. OWL/RDFS rules handle the subproperty, inverse, and property-chain examples depending on GraphDB ruleset support. The >60% numerical threshold is a **custom project rule**, so its class and exposureShare results must come from our derived file or a dedicated custom rule/materialization, not from OWL alone.

## Sources and attribution

Official O*NET® 31.0 Database, U.S. Department of Labor / ETA, National Center for O*NET Development, **CC BY 4.0**. Each original occupational task statement is traceable to its `source_url` in the CSV. Tasks were selected and transcribed; O*NET did **not** publish our AI-overlap labels or skill-to-task mapping.
- O*NET database: https://www.onetcenter.org/database.html
- Occupation task lists: https://www.onetonline.org/search/task/choose/43-9021.00 (and additional links in `Dataset/onet_task_extract_and_annotations.csv`)
- Anthropic Economic Index (identified for later evaluation; not ingested here): https://huggingface.co/datasets/Anthropic/EconomicIndex
- OpenAI GPTs-are-GPTs (identified for later evaluation; not ingested here): https://github.com/openai/GPTs-are-GPTs
- ESCO skill taxonomy (identified for later mapping; not ingested here): https://esco.ec.europa.eu/en

Acknowledgment: AI assistance was used to draft ontology, code, mappings, queries and documentation; students must understand and independently defend and verify all submitted work.

## What the students still need to do

- Verify source extracts and AI overlap judgements; inspect at least a few tasks against O*NET.
- Actually launch Protégé and GraphDB and capture **real** screenshot evidence of ontology, import, query and reasoning.
- Discuss/confirm genuine individual contributions with both members and edit the report if different.
- Submit a ZIP named `AI3001_Iteration1_krr-51-jobshield_kg.zip` in Google Classroom.
- Explain limitations: no validated task-exposure scoring, small sample, manual skill mappings, BI Analyst as a proxy for Data Analyst, and no full ESCO/Anthropic join yet.
'''
(ROOT/'README.md').write_text(readme,encoding='utf-8')
(ROOT/'requirements.txt').write_text('rdflib>=7.0,<8.0\ngraphviz>=0.20,<1.0\nreportlab>=4.0,<5.0\n',encoding='utf-8')
(D/'DATA_PROVENANCE_AND_LICENSE.md').write_text('''# Data provenance and licenses

**O*NET 31.0** (https://www.onetcenter.org/database.html) is distributed under CC BY 4.0; attribution: U.S. Department of Labor / Employment and Training Administration and National Center for O*NET Development. Each task row retains its O*NET OnLine task listing URL. Extraction is an 11-occupation selected subset, not the official downloadable complete raw database. For a larger subset, download official data from the O*NET site and validate task identifiers and category ratings.

**Fields with original source grounding:** `soc_code`, occupation title, O*NET task text. Task IDs generated here (code-NN) are local identifiers, not official Task IDs.

**Team-created fields and relations:** selected core flags beyond cases checked on the O*NET detail page; `task_skills` and `curated_role_skill_map.csv`; task -> AI category; category -> aiOverlap; related occupation links. These are useful classroom hypotheses, not O*NET, ESCO, Anthropic or OpenAI factual classifications. The sample is not representative and should not support employment-risk recommendations without expert calibration.

**Source material:** `onet_occupation_extract.csv` and `onet_task_extract_and_annotations.csv` reproduce a short cited subset of original task text with direct source links. The full original O*NET 31.0 files are *not* included. If your instructor interprets “original dataset” strictly as official unmodified CSVs, download and include them separately from https://www.onetcenter.org/database.html.

Other proposed sources (ESCO, Anthropic Economic Index, GPTs-are-GPTs) are listed for future iteration but their data are not integrated in this demo. No claims from them are used to compute the current overlap percentages.
''',encoding='utf-8')

# PDF progress report with explicit gaps not bogus screenshots or contributions.
style=getSampleStyleSheet()
style.add(ParagraphStyle(name='CoverTitleX',parent=style['Title'],fontName='Helvetica-Bold',fontSize=19,leading=25,textColor=colors.HexColor('#12375B'),spaceAfter=14))
style.add(ParagraphStyle(name='SectionX',parent=style['Heading2'],textColor=colors.HexColor('#204D77'),fontSize=12,leading=16,spaceBefore=12,spaceAfter=6))
style.add(ParagraphStyle(name='SmallX',parent=style['BodyText'],fontSize=9,leading=14,spaceAfter=6))
style.add(ParagraphStyle(name='TinyX',parent=style['BodyText'],fontSize=8,leading=11))
styles=style
story=[]
def P(txt,sty='SmallX'):
 story.append(Paragraph(escape(unescape(txt)),styles[sty]))
def H(txt):P(txt,'SectionX')
P('JobShield KG - Iteration 1 Progress Report','CoverTitleX')
P('AI-3001 | Knowledge Representation &amp; Reasoning | 15 November 2026')
P('Team: krr-51-jobshield_kg | Section: AI-C | Domain: Career &amp; Skills')
P('Members: Afnan Bin Qamar Abbasi (24I-3139) and Hamza Sardar Khan (24I-0089)')
H('1. Approved problem and Iteration 1 focus')
P('JobShield KG explains how occupation tasks relate to skills, AI capability categories and potential reskilling routes. This iteration delivers the symbolic backbone: OWL/RDF ontology, cited tasks, RDF instance graph, SPARQL querying and inference examples. A chatbot, embeddings and the final grounded-LLM evaluation are not required in this iteration.')
H('2. Deliverable status - generated and locally tested')
status=[
 ['Artifact','Measured status'],
 ['Competency questions','15 questions and CQ-to-KG mapping file'],
 ['Ontology / T-Box','16 classes; more than 8 properties; inverse, subclass, subproperty, chain, restriction'],
 ['RDF / A-Box',f"{met['instance_triples']} instance triples; {met['combined_triples']} asserted total"],
 ['Data extract','11 occupations, 66 selected source-backed task statements, 28 skills, 12 capability categories'],
 ['SPARQL',f"{met['successful_queries']} queries with saved non-empty result CSV files"],
 ['Inference',f"{met['derived_triples']} new derived triples; 4 explained examples"],
 ['Visuals','Knowledge graph and ontology diagrams provided as PNG and SVG'],
 ['GraphDB / Protégé demo','PENDING: manual local import and screenshot evidence'],
]
t=Table([[Paragraph(str(x),styles['TinyX']) for x in row] for row in status],colWidths=[140,345],repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DBEAFE')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),0.25,colors.HexColor('#CBD5E1')),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.append(t)
H('3. T-Box vs A-Box and core modeling')
P('T-Box: Occupation, Task, CoreTask, Skill, EssentialSkill, TransferableSkill, TechnicalSkill, OccupationFamily, AICapability and other classes; hasTask, hasCoreTask, requiresSkill, taskNeedsSkill, inFamily, hasCapability, evidencedBy, and properties. A-Box: named occupations, tasks, skills, categories and relationships. Inferences include subproperty inheritance, inverse relations and the occupation -> task -> skill property chain. The numerical &gt;60% exposure threshold is evaluated as a separate project rule, not an OWL restriction.')
H('4. Data cleaning and URI design')
P('Official O*NET occupation codes are stable keys. Task labels were transcribed as a selected 6-task excerpt per occupation; we normalized filenames / URI-safe skill names and assigned local task IDs (e.g., 43-9021.00/01). The URI scheme is https://jobshield.example.org/resource/occupation/43-9021.00 and related /task/, /skill/, /capability/, /source/ paths, with schema at /ontology#. These are demonstration namespace URIs, not a deployed website.')
H('5. Research limitations and ethical interpretation')
P('O*NET supplies cited occupation/task text, but skill assignments, task-skill associations, core-sample flags, related-job links and AI-capability overlap are curated hypotheses. Scores measure the fraction of selected sampled core tasks with project-defined AI overlap. They do not measure displacement, prediction accuracy or real employee risk. Our current prototype covers 11 occupations; the approved proposal targets about 30-60 later. Anthropic, ESCO and GPTs-are-GPTs are not yet ingested. Business Intelligence Analyst is an explicit proxy for a Data Analyst role.')
H('6. Issues faced and pending work')
P('The remote O*NET machine-readable CSV download was not available from the artifact-building runtime, so a directly cited 11-occupation source extract was prepared and included; the complete original official data archive is not packaged. Python/RDFLib tests run locally; GraphDB and Protégé have not been operated on a student computer. Before submission, download full original CSV files if the instructor requires raw originals, inspect source annotations, import graph in GraphDB and take screenshots.')
H('7. Individual contribution - proposed allocation; verify before submitting')
P('Suggested team allocation (NOT a claim of already completed individual work): Hamza Sardar Khan - RDF construction, SPARQL verification, GraphDB demo; Afnan Bin Qamar Abbasi - ontology modeling review, source/exposure annotation validation, Protégé demo. Both must understand the full project and revise this section to reflect work actually performed. AI assistance was used to generate an initial implementation and documentation.')
H('8. Evidence files and reproducibility')
P('See Scripts/build_graph.py, Scripts/run_queries.py, Scripts/test_project.py, Results/statistics.json, Results/inference_examples.md, SPARQL_Queries/*.rq, Results/*.csv, Ontology/jobshield_ontology.ttl, RDF_Knowledge_Graph/*.ttl and Visualization/*.png. The README explains all local commands and imports. Evidence screenshots of local applications must be added by the team.')
H('9. Sources')
P('O*NET 31.0 Database: https://www.onetcenter.org/database.html (CC BY 4.0), U.S. Department of Labor / ETA. Individual O*NET OnLine URLs are preserved in Dataset source columns. GraphDB documentation: https://graphdb.ontotext.com/documentation/master/create-your-first-repository.html. The approved problem statement and iteration requirements are in the instructor-provided files.')
pdf=REP/'Iteration1_Progress_Report.pdf'
doc=SimpleDocTemplate(str(pdf),pagesize=A4,rightMargin=51,leftMargin=51,topMargin=51,bottomMargin=51,title='JobShield KG Iteration 1 Progress Report',author='JobShield KG Team')
doc.build(story)
print('Created report',pdf,'and CQs',len(CQS))
