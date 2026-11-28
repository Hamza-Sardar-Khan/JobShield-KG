"""JobShield KG Iteration 1: build a traceable classroom-scale RDF graph.
Data: selected O*NET OnLine occupation tasks, plus explicitly curated annotations.
Usage: python Scripts/build_graph.py (from project root).
"""
from __future__ import annotations
import csv, json, re
from pathlib import Path
from collections import defaultdict
from rdflib import Graph, Namespace, Literal, RDF, RDFS, OWL, XSD, URIRef
from rdflib.namespace import SKOS, DCTERMS

ROOT = Path(__file__).resolve().parents[1]
D=ROOT/'Dataset'; O=ROOT/'Ontology'; K=ROOT/'RDF_Knowledge_Graph'; R=ROOT/'Results'
for p in (D,O,K,R): p.mkdir(exist_ok=True, parents=True)
JS = Namespace('https://jobshield.example.org/ontology#')
RES = Namespace('https://jobshield.example.org/resource/')
SCHEMA=Graph(); DATA=Graph()
for g in (SCHEMA,DATA):
    for p,u in [('js',JS),('res',RES),('rdfs',RDFS),('owl',OWL),('skos',SKOS),('dct',DCTERMS),('xsd',XSD)]: g.bind(p,u)

def label(g, subject, name, desc=None):
    g.add((subject, RDFS.label, Literal(name, lang='en')))
    if desc:g.add((subject,RDFS.comment,Literal(desc,lang='en')))

def clazz(name, desc, parent=None):
    uri=JS[name];SCHEMA.add((uri,RDF.type,OWL.Class));label(SCHEMA,uri,name,desc)
    if parent: SCHEMA.add((uri,RDFS.subClassOf,JS[parent]));return uri

def prop(name, desc, domain=None, range_=None, kind='Object', sub=None, inverse=None):
    uri=JS[name];SCHEMA.add((uri,RDF.type,OWL.ObjectProperty if kind=='Object' else OWL.DatatypeProperty));label(SCHEMA,uri,name,desc)
    if domain:SCHEMA.add((uri,RDFS.domain,JS[domain]))
    if range_:SCHEMA.add((uri,RDFS.range,JS[range_] if kind=='Object' else XSD[range_]))
    if sub:SCHEMA.add((uri,RDFS.subPropertyOf,JS[sub]))
    if inverse:SCHEMA.add((uri,OWL.inverseOf,JS[inverse]))

# T-BOX
for n,d,p in [
 ('Occupation','A distinct O*NET occupation',None),
 ('HighExposureOccupation','Occupation with curated AI-overlap share greater than 0.60 over sampled core tasks','ExposedOccupation'),
 ('ExposedOccupation','Occupation with at least one selected core task overlapping an AI capability','Occupation'),
 ('Task','Work activity or job duty stated by O*NET',None),
 ('CoreTask','Task explicitly marked as core in this curated extract','Task'),
 ('Skill','Human ability or learned competency',None),
 ('EssentialSkill','General-purpose essential skill','Skill'),
 ('TechnicalSkill','Domain-specific technical skill','Skill'),
 ('TransferableSkill','Skill potentially transferable across roles','Skill'),
 ('SkillCategory','Grouping of related skills',None),
 ('OccupationFamily','Occupational family aligned to leading SOC code',None),
 ('AICapability','Category used to assess possible AI-task overlap',None),
 ('EvidenceSource','Traceable original page or dataset for an explicit item',None),
 ('ExposureAssessment','Project-curated overlap decision, not an official O*NET score',None),
 ('TransitionRoute','Potential transition from source occupation to target occupation',None),
 ('WorkContext','Additional occupational context',None),
]:clazz(n,d,p)

for a in [
 ('hasTask','Occupation has an occupational task','Occupation','Task'),
 ('hasCoreTask','Occupation has a task marked core in selected extract','Occupation','CoreTask'),
 ('taskOfOccupation','Task belongs to an occupation','Task','Occupation'),
 ('requiresSkill','Occupation requires a skill (curated demonstration mapping)','Occupation','Skill'),
 ('neededByOccupation','Inverse relationship from skill to an occupation','Skill','Occupation'),
 ('taskNeedsSkill','Task has a task-skill association curated for demo','Task','Skill'),
 ('hasTaskSkill','Inferred occupation skill through a task-skill link','Occupation','Skill'),
 ('inFamily','Occupation belongs to a broad SOC family','Occupation','OccupationFamily'),
 ('hasCapability','Task overlaps a project-defined capability category','Task','AICapability'),
 ('evidencedBy','A resource can be traced to an evidence source','Task','EvidenceSource'),
 ('hasAssessment','Task has a curated exposure assessment','Task','ExposureAssessment'),
 ('assessedCapability','Exposure assessment refers to AI capability','ExposureAssessment','AICapability'),
 ('fromOccupation','Transition route begins at occupation','TransitionRoute','Occupation'),
 ('toOccupation','Transition route ends at occupation','TransitionRoute','Occupation'),
 ('relatedOccupation','Project-curated plausible transition to related occupation','Occupation','Occupation'),
 ('hasSkillCategory','Skill belongs to grouping','Skill','SkillCategory'),
]:prop(*a)
for a in [
 ('socCode','O*NET SOC occupation code','Occupation','string'),
 ('aiOverlap','Whether capability is AI-assisted under a classroom rubric','AICapability','boolean'),
 ('coreInSample','Whether sampled task is treated as core in the demonstrator','Task','boolean'),
 ('exposureShare','Computed fraction of curated core tasks with AI overlap','Occupation','decimal'),
 ('assessmentBasis','Text explaining the project-curated decision','ExposureAssessment','string'),
 ('dataProvenance','Source type and annotation provenance','Occupation','string'),
 ('taskOrder','Order in sample','Task','integer'),
 ('gapCount','Number of missing target skills under the simplified model','TransitionRoute','integer'),
]:prop(*a,kind='Datatype')
SCHEMA.add((JS.hasCoreTask,RDFS.subPropertyOf,JS.hasTask))
SCHEMA.add((JS.hasTask,OWL.inverseOf,JS.taskOfOccupation))
SCHEMA.add((JS.requiresSkill,OWL.inverseOf,JS.neededByOccupation))
# OWL property chain: occupation hasTask task; task taskNeedsSkill skill => occupation hasTaskSkill skill
from rdflib.collection import Collection
chain=URIRef(str(RES)+'property-chain-has-task-skill')
Collection(SCHEMA,chain,[JS.hasTask,JS.taskNeedsSkill]);SCHEMA.add((JS.hasTaskSkill,OWL.propertyChainAxiom,chain))
# Restriction: CoreTask is a Task with some skill, expressed as a named restriction example
restr=RES['core-task-skill-restriction'];SCHEMA.add((restr,RDF.type,OWL.Restriction));SCHEMA.add((restr,OWL.onProperty,JS.taskNeedsSkill));SCHEMA.add((restr,OWL.someValuesFrom,JS.Skill));SCHEMA.add((JS.CoreTask,RDFS.subClassOf,restr))

# Source-backed occupation tasks. Manual sample; exact tasks on cited pages; NOT full O*NET dataset.
OCC=[
('43-9021.00','Data Entry Keyers','Office and Administrative Support',
 ['Locate and correct data entry errors, or report them to supervisors.',
 'Compile, sort, and verify the accuracy of data before it is entered.',
 'Compare data with source documents, or re-enter data in verification format to detect errors.',
 'Store completed documents in appropriate locations.',
 'Select materials needed to complete work assignments.',
 'Read source documents such as canceled checks, sales reports, or bills, and enter data in specific data fields or onto tapes or disks for subsequent entry, using keyboards or scanners.'],
 ['Reading Comprehension','Active Listening','Monitoring','Writing','Time Management','Spreadsheet Use','Data Accuracy'],
 ['Data Validation','Data Processing','Data Validation','Records Management','Human Coordination','Data Extraction'],5),
('43-3031.00','Bookkeeping, Accounting, and Auditing Clerks','Office and Administrative Support',
 ['Operate computers programmed with accounting software to record, store, and analyze information.',
 'Check figures, postings, and documents for correct entry, mathematical accuracy, and proper codes.',
 'Comply with federal, state, and company policies, procedures, and regulations.',
 'Operate 10-key calculators, typewriters, and copy machines to perform calculations and produce documents.',
 'Receive, record, and bank cash, checks, and vouchers.',
 'Code documents according to company procedures.'],
 ['Mathematics','Active Listening','Critical Thinking','Reading Comprehension','Writing','Spreadsheet Use','Accounting Software','Data Accuracy'],
 ['Data Processing','Data Validation','Human Judgement','Data Processing','Physical Handling','Data Classification'],3),
('43-6014.00','Secretaries and Administrative Assistants, Except Legal, Medical, and Executive','Office and Administrative Support',
 ['Answer telephones and give information to callers, take messages, or transfer calls to appropriate individuals.',
 'Greet visitors or callers and handle their inquiries or direct them to the appropriate persons according to their needs.',
 'Create, maintain, and enter information into databases.',
 'Use computers for various applications, such as database management or word processing.',
 'Operate office equipment, such as fax machines, copiers, or phone systems and arrange for repairs when equipment malfunctions.',
 'Set up and manage paper or electronic filing systems, recording information, updating paperwork, or maintaining documents, such as attendance records, correspondence, or other material.'],
 ['Active Listening','Speaking','Reading Comprehension','Writing','Time Management','Spreadsheet Use','Records Management','Data Accuracy'],
 ['Human Coordination','Human Coordination','Data Processing','Text Generation','Physical Handling','Records Management'],3),
('43-4051.00','Customer Service Representatives','Office and Administrative Support',
 ['Confer with customers by telephone or in person to provide information about products or services, take or enter orders, cancel accounts, or obtain details of complaints.',
 'Keep records of customer interactions or transactions, recording details of inquiries, complaints, or comments, as well as actions taken.',
 'Check to ensure that appropriate changes were made to resolve customers\' problems.',
 'Contact customers to respond to inquiries or to notify them of claim investigation results or any planned adjustments.',
 'Determine charges for services requested, collect deposits or payments, or arrange for billing.',
 'Complete contract forms, prepare change of address records, or issue service discontinuance orders, using computers.'],
 ['Active Listening','Speaking','Reading Comprehension','Critical Thinking','Writing','Service Orientation','Time Management'],
 ['Human Coordination','Records Management','Human Judgement','Human Coordination','Data Processing','Text Generation'],2),
('15-2051.01','Business Intelligence Analysts','Computer and Mathematical',
 ['Generate standard or custom reports summarizing business, financial, or economic data for review by executives, managers, clients, and other stakeholders.',
 'Maintain or update business intelligence tools, databases, dashboards, systems, or methods.',
 'Manage timely flow of business intelligence information to users.',
 'Provide technical support for existing reports, dashboards, or other tools.',
 'Identify and analyze industry or geographic trends with business strategy implications.',
 'Document specifications for business intelligence or information technology reports, dashboards, or other outputs.'],
 ['Critical Thinking','Mathematics','Reading Comprehension','Programming','Data Analysis','SQL','Data Visualization','Statistical Reasoning','Active Listening'],
 ['Report Generation','Software Development','Human Coordination','Human Judgement','Data Analysis','Text Generation'],4),
('15-1252.00','Software Developers','Computer and Mathematical',
 ['Analyze user needs and software requirements to determine feasibility of design within time and cost constraints.',
 'Develop or direct software system testing or validation procedures, programming, or documentation.',
 'Confer with systems analysts, engineers, programmers and others to design systems and to obtain information on project limitations and capabilities, performance requirements and interfaces.',
 'Modify existing software to correct errors, adapt it to new hardware, or upgrade interfaces and improve performance.',
 'Prepare reports or correspondence concerning project specifications, activities, or status.',
 'Analyze information to determine, recommend, and plan installation of a new system or modification of an existing system.'],
 ['Critical Thinking','Programming','Reading Comprehension','Complex Problem Solving','Software Testing','Systems Analysis','Writing','Active Listening'],
 ['Human Judgement','Software Development','Human Coordination','Software Development','Text Generation','Human Judgement'],4),
('13-1161.00','Market Research Analysts and Marketing Specialists','Business and Financial Operations',
 ['Prepare reports of findings, illustrating data graphically and translating complex findings into written text.',
 'Seek and provide information to help companies determine their position in the marketplace.',
 'Conduct research on consumer opinions and marketing strategies, collaborating with marketing professionals, statisticians, pollsters, and other professionals.',
 'Collect and analyze data on customer demographics, preferences, needs, and buying habits to identify potential markets and factors affecting product demand.',
 'Devise and evaluate methods and procedures for collecting data, such as surveys, opinion polls, or questionnaires, or arrange to obtain existing data.',
 'Gather data on competitors and analyze their prices, sales, and method of marketing and distribution.'],
 ['Critical Thinking','Reading Comprehension','Writing','Data Analysis','Statistical Reasoning','Active Listening','Data Visualization','Speaking'],
 ['Report Generation','Data Extraction','Human Coordination','Data Analysis','Human Judgement','Data Analysis'],4),
('27-3042.00','Technical Writers','Arts, Design, Entertainment, Sports, and Media',
 ['Organize material and complete writing assignment according to set standards regarding order, clarity, conciseness, style, and terminology.',
 'Maintain records and files of work and revisions.',
 'Edit, standardize, or make changes to material prepared by other writers or establishment personnel.',
 'Analyze developments in specific field to determine need for revisions in previously published materials and development of new material.',
 'Review published materials and recommend revisions or changes in scope, format, content, and methods of reproduction and binding.',
 'Select photographs, drawings, sketches, diagrams, and charts to illustrate material.'],
 ['Writing','Reading Comprehension','Active Listening','Speaking','Critical Thinking','Documentation Tools','Data Visualization'],
 ['Text Generation','Records Management','Text Generation','Human Judgement','Human Judgement','Human Judgement'],4),
('15-1232.00','Computer User Support Specialists','Computer and Mathematical',
 ['Oversee the daily performance of computer systems.',
 'Set up equipment for employee use, performing or ensuring proper installation of cables, operating systems, or appropriate software.',
 'Read technical manuals, confer with users, or conduct computer diagnostics to investigate and resolve problems or to provide technical assistance and support.',
 'Answer user inquiries regarding computer software or hardware operation to resolve problems.',
 'Install and perform minor repairs to hardware, software, or peripheral equipment, following design or installation specifications.',
 'Confer with staff, users, and management to establish requirements for new systems or modifications.'],
 ['Active Listening','Speaking','Critical Thinking','Reading Comprehension','Troubleshooting','Systems Analysis','Service Orientation','Hardware Maintenance'],
 ['Human Judgement','Physical Handling','Human Judgement','Human Coordination','Physical Handling','Human Coordination'],3),
('13-1071.00','Human Resources Specialists','Business and Financial Operations',
 ['Interpret and explain human resources policies, procedures, laws, standards, or regulations.',
 'Hire employees and process hiring-related paperwork.',
 'Maintain current knowledge of Equal Employment Opportunity (EEO) and affirmative action guidelines and laws, such as the Americans with Disabilities Act (ADA).',
 'Prepare or maintain employment records related to events, such as hiring, termination, leaves, transfers, or promotions, using human resources management system software.',
 'Address employee relations issues, such as harassment allegations, work complaints, or other employee concerns.',
 'Review employment applications and job orders to match applicants with job requirements.'],
 ['Speaking','Active Listening','Reading Comprehension','Critical Thinking','Writing','Regulatory Knowledge','Records Management'],
 ['Human Judgement','Human Coordination','Human Judgement','Records Management','Human Coordination','Data Classification'],3),
('13-1151.00','Training and Development Specialists','Business and Financial Operations',
 ['Present information with a variety of instructional techniques or formats, such as role playing, simulations, team exercises, group discussions, videos, or lectures.',
 'Obtain, organize, or develop training procedure manuals, guides, or course materials, such as handouts or visual materials.',
 'Evaluate modes of training delivery, such as in-person or virtual, to optimize training effectiveness, training costs, or environmental impacts.',
 'Offer specific training programs to help workers maintain or improve job skills.',
 'Assess training needs through surveys, interviews with employees, focus groups, or consultation with managers, instructors, or customer representatives.',
 'Monitor, evaluate, or record training activities or program effectiveness.'],
 ['Speaking','Learning Strategies','Active Listening','Active Learning','Critical Thinking','Monitoring','Reading Comprehension','Instructional Design'],
 ['Human Coordination','Text Generation','Human Judgement','Human Coordination','Human Coordination','Data Analysis'],3),
]
CAPS={
 'Data Validation':(True,'Checking machine-readable entries for discrepancies can be partially AI-assisted'),
 'Data Processing':(True,'Structured digital data handling can be partially AI-assisted'),
 'Data Extraction':(True,'Extracting structured fields from documents can be partially AI-assisted'),
 'Records Management':(True,'Updating or retrieving electronic records can be partly automated; physical records may not'),
 'Data Classification':(True,'Categorizing textual or digital records can be partly AI-assisted'),
 'Text Generation':(True,'Drafting and editing routine texts can be AI-assisted'),
 'Report Generation':(True,'Draft reports can be produced with AI; human verification remains necessary'),
 'Data Analysis':(True,'Selected computational analysis can be AI-assisted'),
 'Software Development':(True,'Selected coding and tests can be AI-assisted; not all engineering judgement'),
 'Human Judgement':(False,'Accountability, ethical discretion, and case-specific judgement are not treated as directly automatable'),
 'Human Coordination':(False,'Live interpersonal care, negotiation, or facilitation is not treated as directly automatable'),
 'Physical Handling':(False,'Physical manipulation of equipment or materials is not treated as generative-AI automatable'),
}
# For each task's taskNeedsSkill link we manually choose from the source occupation skill set using stable rules.
TASK_SKILL_RULES={
 'Data Validation':['Data Accuracy','Critical Thinking','Monitoring'],
 'Data Processing':['Spreadsheet Use','Mathematics','Data Analysis'],
 'Data Extraction':['Reading Comprehension','Data Accuracy','Data Analysis'],
 'Records Management':['Records Management','Writing','Data Accuracy'],
 'Data Classification':['Critical Thinking','Data Accuracy','Reading Comprehension'],
 'Text Generation':['Writing','Documentation Tools','Reading Comprehension'],
 'Report Generation':['Writing','Data Visualization','Data Analysis'],
 'Data Analysis':['Data Analysis','Statistical Reasoning','Critical Thinking'],
 'Software Development':['Programming','Software Testing','Systems Analysis'],
 'Human Judgement':['Critical Thinking','Reading Comprehension','Regulatory Knowledge'],
 'Human Coordination':['Active Listening','Speaking','Service Orientation'],
 'Physical Handling':['Hardware Maintenance','Troubleshooting','Time Management'],
}
ESSENTIAL={'Reading Comprehension','Active Listening','Monitoring','Writing','Critical Thinking','Speaking','Active Learning','Learning Strategies','Mathematics'}
TRANSFERABLE={'Time Management','Service Orientation','Complex Problem Solving','Systems Analysis','Troubleshooting'}
SKILL_CATS={
 'Communication':{'Reading Comprehension','Active Listening','Writing','Speaking','Service Orientation','Documentation Tools'},
 'Analytical':{'Critical Thinking','Mathematics','Data Analysis','Data Accuracy','Statistical Reasoning','Monitoring'},
 'Technical':{'Spreadsheet Use','SQL','Data Visualization','Programming','Accounting Software','Software Testing','Systems Analysis','Hardware Maintenance','Troubleshooting','Records Management'},
 'Professional':{'Time Management','Learning Strategies','Active Learning','Complex Problem Solving','Regulatory Knowledge','Instructional Design'}
}
# Manual annotations (including skills, core flags outside verified pages, and AI overlaps) are project hypotheses.
FAMILY_IDS={s:re.sub('[^a-z0-9]+','-',s.lower()).strip('-') for *_,s in []}

def sl(s):return re.sub('[^a-z0-9]+','-',s.lower()).strip('-')
def writecsv(name, rows, fields):
    with (D/name).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

ocrows=[]; trows=[]; skrows=[]; caprows=[]; relationrows=[]
all_skills=sorted(set(s for row in OCC for s in row[4]))
for category,items in SKILL_CATS.items():
    r=RES['category/'+sl(category)];DATA.add((r,RDF.type,JS.SkillCategory));label(DATA,r,category)
for skill in all_skills:
    s=RES['skill/'+sl(skill)]
    kind='EssentialSkill' if skill in ESSENTIAL else ('TransferableSkill' if skill in TRANSFERABLE else 'TechnicalSkill')
    DATA.add((s,RDF.type,JS[kind]));label(DATA,s,skill)
    for cat,items in SKILL_CATS.items():
        if skill in items:DATA.add((s,JS.hasSkillCategory,RES['category/'+sl(cat)]))
    skrows.append(dict(skill=skill,category=kind,provenance='O*NET skill term or project-curated technical specialization; assignment to role is team-curated'))

for cap,(flag,why) in CAPS.items():
    u=RES['capability/'+sl(cap)];DATA.add((u,RDF.type,JS.AICapability));label(DATA,u,cap,why);DATA.add((u,JS.aiOverlap,Literal(flag,datatype=XSD.boolean)))
    caprows.append(dict(capability=cap,ai_overlap=str(flag).lower(),rubric=why,source_type='PROJECT_CURATED_HEURISTIC'))

occupation_skills={}
for code,name,family,tasks,skills,caps,core_n in OCC:
    occ=RES['occupation/'+code];occupation_skills[code]=set(skills)
    occsource=f'https://www.onetonline.org/link/details/{code}'
    src=RES['source/onet-'+code];DATA.add((src,RDF.type,JS.EvidenceSource));label(DATA,src,'O*NET OnLine - '+name);DATA.add((src,DCTERMS.identifier,Literal(occsource)))
    fam=RES['family/'+sl(family)];DATA.add((fam,RDF.type,JS.OccupationFamily));label(DATA,fam,family)
    DATA.add((occ,RDF.type,JS.Occupation));label(DATA,occ,name);DATA.add((occ,JS.socCode,Literal(code)));DATA.add((occ,JS.inFamily,fam));DATA.add((occ,DCTERMS.source,URIRef(occsource)))
    DATA.add((occ,JS.dataProvenance,Literal('Occupation and sampled task text from O*NET 31.0 OnLine; skill associations and AI exposure are curated project judgments.')))
    ocrows.append(dict(soc_code=code,occupation=name,family=family,source_url=occsource,selected_task_count=len(tasks),note='Task labels sourced; sampled core flags and skill mappings are project-curated.'))
    for s in skills:
        DATA.add((occ,JS.requiresSkill,RES['skill/'+sl(s)]));relationrows.append(dict(soc_code=code,skill=s,provenance='PROJECT_CURATED_ROLE_SKILL_MAP'))
    # Intentionally leave inferred superclass, hasTask and inverse relationships out of asserted data.
    for idx,(task,cap) in enumerate(zip(tasks,caps),1):
        tu=RES[f'task/{code}/{idx:02d}'];cu=RES['capability/'+sl(cap)]
        core=(idx<=core_n)
        DATA.add((tu,RDF.type,JS.CoreTask if core else JS.Task));label(DATA,tu,task)
        DATA.add((tu,JS.coreInSample,Literal(core,datatype=XSD.boolean)))
        DATA.add((tu,JS.taskOrder,Literal(idx,datatype=XSD.integer)))
        DATA.add((tu,JS.evidencedBy,src));DATA.add((tu,JS.hasCapability,cu))
        DATA.add((occ,JS.hasCoreTask if core else JS.hasTask,tu))
        # assignment is explicitly curated, not a direct O*NET source claim
        selected=[s for s in TASK_SKILL_RULES[cap] if s in skills]
        if not selected:selected=[skills[idx % len(skills)]]
        for s in selected[:2]:DATA.add((tu,JS.taskNeedsSkill,RES['skill/'+sl(s)]))
        asmt=RES[f'assessment/{code}/{idx:02d}'];DATA.add((asmt,RDF.type,JS.ExposureAssessment));DATA.add((asmt,JS.assessedCapability,cu));DATA.add((asmt,JS.assessmentBasis,Literal(CAPS[cap][1])));DATA.add((tu,JS.hasAssessment,asmt))
        trows.append(dict(soc_code=code,task_local_id=f'{code}-{idx:02d}',task_statement=task,core_in_sample=str(core).lower(),capability=cap,ai_overlap=str(CAPS[cap][0]).lower(),task_skills=' | '.join(selected[:2]),source_url=f'https://www.onetonline.org/search/task/choose/{code}',source_scope='O*NET task statement; AI/skill/core-sample labels are manually curated'))
    # Metric intentionally not stored as asserted triple; computed in CQ07 query.

# Named related-occupation candidates are hypotheses for the demo, not O*NET related occupation data.
EDGES=[('43-9021.00','43-3031.00'),('43-9021.00','43-6014.00'),('43-9021.00','15-2051.01'),
 ('43-3031.00','15-2051.01'),('43-6014.00','43-4051.00'),('43-4051.00','13-1071.00'),
 ('15-1232.00','15-1252.00'),('15-1252.00','15-2051.01'),('15-2051.01','13-1161.00'),
 ('13-1161.00','13-1071.00'),('13-1071.00','13-1151.00'),('27-3042.00','13-1151.00'),
 ('43-6014.00','13-1151.00'),('43-4051.00','15-1232.00')]
for a,b in EDGES:DATA.add((RES['occupation/'+a],JS.relatedOccupation,RES['occupation/'+b]))

writecsv('onet_occupation_extract.csv',ocrows,['soc_code','occupation','family','source_url','selected_task_count','note'])
writecsv('onet_task_extract_and_annotations.csv',trows,['soc_code','task_local_id','task_statement','core_in_sample','capability','ai_overlap','task_skills','source_url','source_scope'])
writecsv('curated_role_skill_map.csv',relationrows,['soc_code','skill','provenance'])
writecsv('curated_ai_capability_rubric.csv',caprows,['capability','ai_overlap','rubric','source_type'])
writecsv('skills_vocabulary.csv',skrows,['skill','category','provenance'])
SCHEMA.serialize(destination=str(O/'jobshield_ontology.ttl'),format='turtle')
DATA.serialize(destination=str(K/'jobshield_instances.ttl'),format='turtle')
full=SCHEMA+DATA;full.serialize(destination=str(K/'jobshield_combined.ttl'),format='turtle')
summary={'date':'2026-11-15','occupations':len(OCC),'selected_tasks':len(trows),'skills':len(all_skills),'capabilities':len(CAPS),'ontology_triples':len(SCHEMA),'instance_triples':len(DATA),'combined_triples':len(full),'core_sample_tasks':sum(v['core_in_sample']=='true' for v in trows),'data_provenance':'Official O*NET task statements, project-curated task-to-skill, core-sample and capability exposure annotations'}
(R/'statistics.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,indent=2))
