"""Build the consolidated report from the certified snapshot, traces and reviewed answers."""
import argparse
import csv
import json
import re
import textwrap
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape, quoteattr
import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate,
                               PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from evaluation.review import checked_reviews, summarize
from jobshield.graph import ROOT, BASE
from jobshield.llm import MODEL, SETTINGS

TEAM = {"24I-0089":"Hamza Sardar Khan","24I-3139":"Afnan Bin Qamar Abbasi"}
NAVY="#153745"; GREEN="#0F655A"; TEXT="#172D35"; MUTE="#445B62"; LINE="#C7D8D3"; PALE="#EDF4F1"
WIDTH=A4[0]-92
LAND=landscape(A4)[0]-92
SCRIPTS=ROOT/"evidence/verified"
SCREENS=ROOT/"evidence/screens"

def readj(p):return json.loads(p.read_text(encoding="utf-8"))
def csvrows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.reader(f))
def clean(s):
    return str(s).replace("⇒","=>").replace("→","->").replace("←","<-").replace("\u2011","-").replace("\u2060","")
def esc(s):return escape(clean(s))
def link(url,title=None):
    return f'<link href={quoteattr(url)} color="{GREEN}"><u>{esc(title or url)}</u></link>'
def safe_http(s):
    url=urlparse(s or "")
    return url.scheme in ("http","https") and bool(url.netloc) and not bool(url.username or url.password)

def check_meta(meta,final):
    if {m.get("roll"):m.get("name") for m in meta["members"]}!=TEAM or len(meta["members"])!=2:
        raise ValueError("Expected the two named members and their registered roll numbers.")
    if not final: return
    repo=meta["repository_url"].rstrip("/")
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9-]+/[\w.-]+",repo):raise ValueError("Supply the real GitHub repository URL.")
    if not re.fullmatch("[0-9a-fA-F]{40}",meta["commit"]):raise ValueError("Supply the 40-character submitted code commit.")
    if not safe_http(meta["video_url"]):raise ValueError("Supply the externally hosted demonstration URL.")
    for m in meta["members"]:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}",m["username"]) or not m["contribution"].strip():
            raise ValueError("Supply each member's verified username and actual contribution.")
        if not m["representative_commits"] or not all(re.fullmatch(re.escape(repo)+"/commit/[a-fA-F0-9]{7,40}",u) for u in m["representative_commits"]):
            raise ValueError("Supply representative commit links in the shared repository for both members.")

fonts=Path(reportlab.__file__).parent/"fonts"
for tag,file in [("Vera","Vera.ttf"),("VeraBold","VeraBd.ttf"),("VeraItalic","VeraIt.ttf")]:
    pdfmetrics.registerFont(TTFont(tag,str(fonts/file)))
pdfmetrics.registerFontFamily("Vera",normal="Vera",bold="VeraBold",italic="VeraItalic",boldItalic="VeraBold")
def style(name,size,leading,face="Vera",color=TEXT,after=0):
    return ParagraphStyle(name,fontName=face,fontSize=size,leading=leading,textColor=colors.HexColor(color),
                          spaceAfter=after,alignment=TA_LEFT,splitLongWords=True,allowOrphans=1,allowWidows=1)
ST={"p":style("body",9.9,14.6,after=6),"small":style("small",8.6,12.3,after=4),
    "cell":style("cell",8.1,11.2),"head":style("th",8.2,11,"VeraBold","#FFFFFF"),
    "title":style("title",25,31,"VeraBold",NAVY,8),"sub":style("sub",14,19,"VeraBold",GREEN,5),
    "k":style("k",8.4,12,"VeraBold",GREEN,5),"caption":style("cap",8.2,11.5,"VeraItalic",MUTE,7),
    "code":style("code",8.0,10.8,"Courier",TEXT,0),"big":style("big",35,41,"VeraBold",NAVY,8),
    "lead":style("lead",14.1,20,"Vera",MUTE,13)}
def P(s,kind="p",raw=False):return Paragraph(s if raw else esc(s),ST[kind])
def table(headers,rows,widths,kind="cell"):
    content=[[P(h,"head") for h in headers]]
    for row in rows:content.append([v if isinstance(v,Paragraph) else P(v,kind) for v in row])
    tab=Table(content,colWidths=widths,hAlign="LEFT",repeatRows=1)
    tab.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor(GREEN)),
             ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor(PALE)]),
             ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
             ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
             ("LINEBELOW",(0,-1),(-1,-1),0.5,colors.HexColor(LINE))]))
    return tab

def fig(path,caption,width=WIDTH,height=220):
    im=Image(str(path)); scale=min(width/im.imageWidth,height/im.imageHeight)
    im.drawWidth=im.imageWidth*scale;im.drawHeight=im.imageHeight*scale;im.hAlign="LEFT"
    return [im,Spacer(1,4),P(caption,"caption")]
def screen_figure(name,caption,**kwargs):
    return fig(SCREENS/(name+".png"),caption,**kwargs)
def header(kind,title,desc=None):
    return [P(kind.upper(),"k"),P(title,"title")]+([P(desc)] if desc else [])
def blocks(s):
    return " ".join(s.split())
def chunks(s,max_chars):
    return textwrap.wrap(blocks(s),width=max_chars,break_long_words=False,break_on_hyphens=False) or [""]
def expected(case):
    obj=case["expected"]
    if isinstance(obj,list): return " | ".join(obj)
    lines=[]
    for k,v in obj.items():
        if isinstance(v,dict):v=f"{v['mean_percent']:.2f}% mean. Lowest: "+" / ".join(v["lowest"])
        elif isinstance(v,list):v=" / ".join(v)
        lines.append(f"{k}: {v}")
    return " | ".join(lines)

def decorate(canvas,doc):
    w,h=canvas._pagesize
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor(LINE));canvas.line(46,h-38,w-46,h-38)
    canvas.setFont("VeraBold",8);canvas.setFillColor(colors.HexColor(GREEN));canvas.drawString(46,h-29,"J O B S H I E L D   K G")
    canvas.setFont("Vera",8);canvas.setFillColor(colors.HexColor(MUTE));canvas.drawRightString(w-46,h-29,"AI-3001   /   Knowledge Representation & Reasoning")
    canvas.line(46,34,w-46,34);canvas.setFont("Vera",8);canvas.drawString(46,21,"krr-51-jobshield_kg   /   AI-C")
    canvas.drawRightString(w-46,21,f"Iterations 1 & 2     •     {doc.page}");canvas.restoreState()
def make(out,meta,final=False):
    check_meta(meta,final)
    val=readj(SCRIPTS/"validation.json"); run=readj(ROOT/"evaluation/paired_run.json")
    grade=checked_reviews(run,readj(ROOT/"evaluation/assessment.json")); scores=summarize(run,grade)
    pilot=readj(ROOT/"evaluation/pilot/scores.json"); previous=readj(ROOT/"evaluation/previous_release/scores.json"); rank=readj(SCRIPTS/"transition_example.json")
    cases={r["cq"]:r for r in run["cases"]}; story=[]
    def page(kind,title,desc=None):
        if story:story.append(PageBreak())
        story.extend(header(kind,title,desc))
    def txt(s):story.append(P(s))
    def sub(s):story.append(P(s,"sub"))
    def gaps():story.append(Spacer(1,9))
    def T(headers,rows,widths):story.append(table(headers,rows,widths));gaps()
    def pic(*args,**kwargs):story.extend(fig(*args,**kwargs))
    out.parent.mkdir(parents=True,exist_ok=True)
    doc=BaseDocTemplate(str(out),pagesize=A4,leftMargin=46,rightMargin=46,topMargin=55,bottomMargin=46,
                        title="JobShield KG | Consolidated project report",author="JobShield KG project team")
    for name,size in [("p",A4),("l",landscape(A4))]:
        w,h=size
        doc.addPageTemplates(PageTemplate(id=name,pagesize=size,frames=[Frame(46,45,w-92,h-98,id=name,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=decorate))
    story.extend([Spacer(1,55),P("AI-3001   /   FALL 2026   /   ITERATIONS 1 & 2","k"),P("JobShield KG","big"),
                  P("Explaining occupational AI exposure and skill transitions with a knowledge graph","lead")])
    txt("Which skills in a source occupation’s tasks also appear in a target role, and which target requirements are missing? JobShield answers these questions using named RDF paths. It also shows how the project's exposure labels follow from the sampled tasks.")
    gaps()
    T(["Project team","Roll number"],[[m["name"],m["roll"]] for m in meta["members"]],[WIDTH*.69,WIDTH*.31])
    txt("Section AI-C   •   Team krr-51-jobshield_kg   •   Domain Career & Skills")
    txt("Course instructor Ms. Mehreen Javaid")
    gaps();sub("Measured outcome")
    txt(f"Across ten original questions, the local language model answered {scores['A']['correct']} correctly without the graph and {scores['B']['correct']} with it. The application made graph evidence available for {scores['B']['evidence']} grounded answers. The validation covered {val['ordered_distinct_pairs']} ordered occupation pairs.")
    gaps();sub("Submission record")
    repo=meta.get("repository_url","");video=meta.get("video_url","");commit=meta.get("commit","")
    if repo:story.append(P("Repository  "+link(repo),"small",True))
    if commit:story.append(P("Submitted revision  "+(link(repo.rstrip("/")+"/commit/"+commit,commit) if repo else esc(commit)),"small",True))
    if video:story.append(P("Recorded demonstration  "+link(video),"small",True))
    if not final:
        txt("Working report. The team has not yet supplied its shared GitHub repository, verified member contributions, submission commit and instructor-accessible recording URL. The software, recording and experimental results are available with the handoff.")
    page("01  /  Knowledge model","From O*NET statements to RDF")
    txt("The input contains 11 occupations, 66 task statements, 28 skills, 12 AI-capability categories and 38 sampled core tasks. The five CSVs and their provenance notes are the selected Iteration 1 extract. O*NET supplies occupation identifiers, labels and task text. The project supplies role requirements, task–skill mappings, core flags, AI categories and related-occupation edges. [1]")
    T(["Representation","Design and transformation"],[
       ["T-Box · 186 triples","16 OWL classes, 16 object properties and 8 datatype properties. Domain/range axioms specify intended types. CoreTask is a subclass of Task and has an existential taskNeedsSkill restriction."],
       ["A-Box · 1,190 triples","Local task sequence numbers preserve the order within each occupation. The original builder normalizes names into lowercase hyphenated identifiers, binds SOC codes to roles, deduplicates RDF triples and types boolean and numeric fields."],
       ["Identifiers","Schema namespace https://jobshield.example.org/ontology# and instance base https://jobshield.example.org/resource/. For example, occupation/43-9021.00, task/43-9021.00/02 and skill/spreadsheet-use share stable identifiers across queries."],
       ["Provenance","Each task links to an EvidenceSource, and each assessment links to a project capability with a written rationale. The RDF evidence source points to the occupation details page. The original task CSV separately records the O*NET task-list URL."],
       ["Snapshot","1,376 asserted triples meet the 500-triple requirement. The separate materialization holds 344 additional triples. The combined demonstration graph has 1,720 triples."]],
      [115,WIDTH-115])
    pic(BASE/"Visualization/sample_knowledge_graph.png","Figure 1. Original graph visualization showing how tasks, capabilities, skills and occupations are connected.",height=230)
    page("02  /  Modeling evidence","Inspecting the original graph")
    pic(BASE/"Results/GraphDB_Screenshots/04_visual_graph.png","Figure 2. Iteration 1 GraphDB Visual Graph, captured from the team's imported repository.",height=252)
    pic(BASE/"Results/Protege_Screenshots/05_property_chain.png","Figure 3. Iteration 1 Protégé capture of the hasTaskSkill property chain. The ontology file remains unchanged.",height=252)
    qs=csvrows(BASE/"Report/competency_questions_mapping.csv")[1:]
    for idx,segment in enumerate([qs[:8],qs[8:]]):
        page("03  /  Competency questions",f"Question-to-graph mapping · {idx+1} of 2")
        txt("The complete Iteration 1 question wording is preserved. Q numbers in the last column identify the archived SPARQL files. The evaluation binds the unspecified role in CQ06–CQ09 to Data Entry Keyers.")
        rows=[[f"CQ{int(n):02}",q,pattern+" · "+file.replace("CQ ","Q")] for n,kind,q,pattern,file in segment]
        T(["ID","Original competency question","Path, rule or query"],rows,[39,230,WIDTH-269])
    page("04  /  Symbolic reasoning","Four conclusions and their premises")
    txt("Each conclusion below is absent from the asserted layer and present in the separate derived graph. The original scripts reproduce the materialization from the schema and instances. The GraphDB demonstration imported these results. [2]")
    T(["Rule","Explicit evidence and reasoning","Derived conclusion"],[
      ["RDFS subproperty","Data Entry Keyers hasCoreTask task /01. The ontology declares hasCoreTask a subproperty of hasTask.","The role hasTask /01. A supplemental task, /06, already has an explicit hasTask link."],
      ["OWL inverse","The role hasTask /06. The schema declares hasTask inverseOf taskOfOccupation.","Task /06 taskOfOccupation Data Entry Keyers. The stored subject and object reverse."],
      ["OWL property chain","The role owns task /01 through hasCoreTask. The task needs Data Accuracy. The chain hasTask / taskNeedsSkill entails hasTaskSkill.","Data Entry Keyers hasTaskSkill Data Accuracy. The inferred set can differ from the curated requiresSkill list."],
      ["Numerical project rule","Four of the role's five sampled core tasks link to a capability with aiOverlap=true. The materializer compares the exact ratio with 0.60.","The role is a HighExposureOccupation because 4/5 exceeds 0.60. This classification concerns the finite curated sample."]],
      [99,208,WIDTH-307])
    sub("How to reproduce the distinction")
    txt("Run Q10 on asserted data and then on asserted plus derived data. Only the latter returns the four occupations classified by the threshold. Q12 selects every hasTask link for Data Entry Keyers, so its six results include the explicitly assigned supplemental task. CQ07 specifically asks for the five newly inferred links.")
    pic(BASE/"Results/GraphDB_Screenshots/13_query_10.png","Figure 4. Archived GraphDB execution of Q10 on the materialized import. The local verifier checks assertion-layer membership separately.",height=190)
    page("05  /  Modern reasoning","Following intermediate entities")
    txt("An employment transition can ask three different things: whether a source task uses a target skill, which required skills the target adds, and whether curated career links connect the roles. A single similarity number would hide these distinctions. Option C implements all three directly over the original predicates. [3, 4]")
    T(["Operation","Algorithm and interpretation"],[
      ["Task–skill witness","Enumerate tasks owned by the source, follow taskNeedsSkill, then traverse the target’s requiresSkill edge backwards. Retain the task, skill, target and all three stored triples. A path is a graph finding."],
      ["Skill gap","Take target required skills minus source required skills. The negative finding is relative to the complete local lists under a closed-world comparison. OWL’s open-world semantics alone cannot establish that a worker lacks a skill."],
      ["Shortest route","Breadth-first search explores directed relatedOccupation edges in increasing hop count. Mark each vertex on discovery and keep one predecessor path. Alphabetical neighbor order resolves equal-length ties. A missing route is meaningful only in this subgraph."],
      ["Ranking","Rank reachable roles by the fewest missing target skills, then the greatest fraction of target skills already covered, then fewest hops, then role name. A curated edge or high rank does not validate employability. No new occupation edge is predicted or written."]],
      [113,WIDTH-113])
    sub("Two roles, three answers")
    txt("Data Entry Keyers → Business Intelligence Analysts has two task-level bridges, Active Listening and Reading Comprehension. The two role profiles differ by seven target-only requirements, including SQL. Separately, a direct curated relatedOccupation edge connects the roles in one hop.")
    txt("The shortest route from Data Entry Keyers to Human Resources Specialists uses three edges through Business Intelligence Analysts and Market Research Analysts and Marketing Specialists. The directed graph has no return route from Technical Writers to Data Entry Keyers.")
    story.extend(screen_figure("09_complete_bridges","Execution detail. Both complete three-edge witnesses are shown in their stored RDF direction.",height=183))
    page("06  /  Validation","Testing all occupation pairs")
    T(["Measure","Observed result","Independent check"],[
        ["Snapshot","67 / 67 original files match","SHA-256 vs the extracted final archive inventory; the historical build reproduced all five Turtle graphs up to blank-node renaming."],
        ["Typed witnesses",str(val['typed_path_witnesses']),"The complete Python tuple set equals the uncapped SPARQL SELECT of source, task, skill and target."],
        ["Ordered pairs",f"{val['ordered_distinct_pairs']} tested; {val['reachable_pairs']} reachable; {val['unreachable_pairs']} unreachable","Every BFS result agrees with an independent all-pairs distance matrix and SPARQL reachability. Every hop exists as a directed RDF edge."],
        ["Skill sets","110 / 110 pairs","Bridge skill sets and missing requirement sets independently match joins and set differences computed from the unchanged CSVs."],
        ["SPARQL","12 / 12 nonempty","All saved output multisets match the Iteration 1 CSVs. Row ordering tied on a query key may vary across engines."],
        ["Inferences","4 checked examples","Each new conclusion is present in the materialized layer and absent from asserted data. The full high-exposure class matches the strict sampled-core threshold."]],
       [96,124,WIDTH-220])
    sub("Top reachable transitions from Data Entry Keyers")
    T(["Target","Missing","Coverage","Hops"],[[r["target"],len(r["missing"]),f"{r['coverage']:.1%}",r["hops"]] for r in rank[:3]],[WIDTH-159,56,62,41])
    txt("The leading target shares six of its eight required skills. The two missing skills are Records Management and Speaking. The ranking uses role requirements, while the witness view uses task-linked skills. The full ordered-pair file includes the unreachable and zero-bridge cases.")
    page("07  /  Application","How a question reaches the model")
    T(["Stage","What happens at execution time"],[
      ["1. Bind the question","Normalize occupational labels, SOC codes and documented aliases. Bind a supported intent such as skill difference, shortest route, exposure, source lookup or a symbolic rule. Missing bindings and unsupported domains trigger a response before model generation."],
      ["2. Retrieve","Read the frozen RDF layers and perform the requested joins, traversals or aggregations. Each live result receives a local evidence ID, its method, the actual triples with assertion status and available occupational sources. [3, 5]"],
      ["3. Generate","Use all projected RDF result facts as external knowledge for a local Qwen2.5-3B-Instruct GGUF. The prompt requests faithful reproduction of every record with its evidence ID. Clear the model state for each call. The UI retains the complete proof for inspection. This adapts retrieval-augmented generation to structured records. [6, 7, 8]"],
      ["4. Inspect","The Streamlit interface shows generated prose separately from evidence, expands individual records, exposes the exact context, warns about missing or unresolvable inline IDs and exports JSON. Cached read-only graph and serialized model access serve reruns. [9]"]],
      [106,WIDTH-106])
    story.extend(screen_figure("04_live_qa","Figure 5. A real Streamlit request resolves a Data Processing task for Data Entry Keyers and calls the local model. Graph records remain accessible below the answer.",height=250))
    page("08  /  Execution evidence","Inspect the proof and the refusal")
    story.extend(screen_figure("10_complete_evidence","Figure 6. Expanded live record with explicit RDF triples and the occupation-specific source URL. The task-to-skill annotation is project-curated.",height=264))
    story.extend(screen_figure("06_abstention","Figure 7. A salary question stops at retrieval. An absent salary field provides no basis for a model-generated numerical answer.",height=254))
    page("09  /  Paired experiment","What grounding changed")
    txt("The ten questions are CQ01–CQ09 and CQ12. The two arms use identical question text, common instructions, the same GGUF digest, ChatML template, 8,192-token context and 1,400-token output limit. Decoding is greedy with temperature 0, top-k 1, top-p 1, seed 51 and repeat penalty 1.05. Each call starts fresh. Arm order alternates by question. B alone receives query-time graph records.")
    txt("The reference is independent of the prompting code. It uses occupation, task and skill CSVs, the archived reachability query and exact counts from the sampled core flags. CQ06 binds Data Processing exactly; both arms share the role binding for CQ06–09. Completeness and relationship direction are required. CQ01 also requires a correct task example.")
    T(["Primary run · 10 questions","LLM only","LLM + KG"],[
        ["Completely correct",f"{scores['A']['correct']}/10",f"{scores['B']['correct']}/10"],
        ["Answer with an unsupported material claim",f"{scores['A']['unsupported']}/10",f"{scores['B']['unsupported']}/10"],
        ["Inspectable answer-specific evidence available",f"{scores['A']['evidence']}/10",f"{scores['B']['evidence']}/10"],
        ["Model emitted a resolvable evidence ID",f"{scores['A']['valid_inline_id']}/10",f"{scores['B']['valid_inline_id']}/10"],
        ["Every retrieved record cited",f"{scores['A']['complete_citation_coverage']}/10",f"{scores['B']['complete_citation_coverage']}/10"]],[WIDTH-170,80,90])
    right = [k for k,r in grade.items() if r["B"]["correct"]]
    both = [k for k,r in grade.items() if r["A"]["correct"] and r["B"]["correct"]]
    txt("Complete grounded answers: "+(", ".join(right) or "none")+". Both arms were correct on "+(", ".join(both) or "zero questions")+".")
    for k,r in grade.items():
        if not r["B"]["correct"]:
            story.append(P(k+" · "+r["B"]["note"],"small"))
    limited = sum(c["A"]["finish_reason"]=="length" for c in run["cases"])
    txt(f"The reader can use the app’s traces to disprove an incorrect claim. Valid inline evidence IDs occurred in {scores['B']['valid_inline_id']} grounded answers. The baseline reached the output limit in {limited} cases. Unsupported figures count answers containing at least one material unsupported claim.")
    txt("In this revised run, the model-only responses abstained on all ten project-specific questions. This measures availability of the finite sample’s facts, as well as the model’s ability to state them. It cannot establish general language-model accuracy.")
    sub("Development history")
    txt(f"The initial 1.5B pilot scored {pilot['A']['correct']}/10 without the graph and {pilot['B']['correct']}/10 with it. The first delivered 1.5B release scored {previous['A']['correct']}/10 and {previous['B']['correct']}/10. Both are preserved. The revised run uses a larger 3B model, a longer common response budget, complete facts with explicit route endpoints and a citation coverage check. The comparison measures the combined revision; it does not isolate the model-size effect. The same ten questions informed the changes, so the primary comparison remains a development-set result.")
    page("10  /  Explainability","Three answers with their evidence")
    for ident,label,explanation,layers in [
        ("CQ06","Explicit task evidence","E1 connects occupation/43-9021.00 through hasCoreTask to task /02. The task carries hasCapability data-processing and taskNeedsSkill spreadsheet-use. Its English label supplies the text. The RDF evidence source resolves to the O*NET details page for 43-9021.00.","Explicit task/capability/skill edges; their occupational text has O*NET provenance. The skill and capability annotations are curated."),
        ("CQ07","A rule-derived membership","E1–E5 each contain an explicit hasCoreTask premise, the RDFS subproperty axiom and a derived hasTask conclusion. For E1 the object is task/43-9021.00/01. The sixth task already has an explicit hasTask membership and is excluded from this inferred-only answer.","Explicit premise and schema; logically inferred membership conclusions."),
        ("CQ12","A finite-graph comparison","E1 collects the two complete explicit requiresSkill lists. Taking the target set minus the source set leaves seven labels. Source absence is checked against this local closed list and does not describe an individual worker’s ability.","Explicit role-skill assertions; set difference computed during retrieval.")]:
        item=cases[ident]; sub(ident+"  /  "+label)
        story.append(P(item["question"],"small"))
        story.append(P(explanation,"small"))
        story.append(P(layers,"caption"))
        story.append(P("Generated response · "+blocks(item["B"]["answer"]),"small"))
        gaps()
    page("11  /  Boundaries","Interpretation and reproducibility")
    txt("The benchmark measures exact agreement with a small curated graph. O*NET grounds occupational descriptions and task language. The task-skill links, capability rubric and transition links are classroom judgments. A missing edge can reflect the sample. The overlap share cannot estimate employment loss or labor-market prevalence.")
    txt("The natural-language router recognizes supported intent and entity forms. Some paraphrases or compound questions may require rephrasing. It does not induce a general SPARQL program from arbitrary language. Each answer supplies projected RDF facts to the model; the complete RDF proof and provenance remain available in the UI and raw run. A small local model can omit names, reverse the direction of an edge or disregard citation instructions even when retrieval is correct.")
    txt("A single deterministic run per condition, ten questions, a repeated focus on Data Entry Keyers, the use of development questions for prompt revision and AI-assisted semantic assessment all limit generalization. The two team members should review the graded rows and repeat the demo on the actual submission laptop.")
    sub("Reproduction index")
    T(["Artifact","What it verifies"],[
        ["evidence/iteration1-sha256.txt","Fingerprint of every frozen file, including curated data, ontology and graph screenshots."],
        ["evidence/verified/","All 12 rerun CSVs, per-pair distances and gaps, ranked transition example and the validation JSON."],
        ["evaluation/","Twenty primary raw responses, complete messages, evidence records, expected answers, fingerprints, assessments, scores and six-column comparison. The initial pilot and first delivered release are preserved separately."],
        ["jobshield/ and app.py","RDF traversal, natural-language routing, rules and witnessed retrieval, prompt assembly, local model and Streamlit interface."],
        ["README.md and SUBMISSION.md","CPU model setup, pinned model verification, member workflow, contribution evidence, reproducible PDF and live viva sequence."]],
       [153,WIDTH-153])
    extra_path=ROOT/"evaluation/additional_review.json"
    if extra_path.exists():
        extra=readj(extra_path)
        page("Additional validation","Different occupations and question wording")
        txt("The revised application was checked with additional role profiles and question forms. References use the original CSVs. These results supplement the ten-CQ development comparison and do not change its denominator. The check found a substring-routing error in Human Resources Specialists, which was fixed and covered by a regression test before rerunning the questions.")
        T(["Question","Observed assessment"],[[r["question"],r["note"]] for r in extra["cases"]],[WIDTH*.52,WIDTH*.48])
        txt(f"Supported questions completely correct: {extra['supported_correct']}/{extra['supported_total']}. Unsupported questions stopped before generation: {extra['abstentions']}/{extra['unsupported_total']}. Full model text, references, evidence and settings are retained in evaluation/additional_run.json.")
    page("12  /  Independent research","Sources and implementation decisions")
    sources=[
        ("1","National Center for O*NET Development. O*NET Database and license.","https://www.onetcenter.org/database.html","Supports the occupational identifiers and attributed source text. The frozen extract identifies its upstream release as O*NET 31.0."),
        ("2","Hitzler et al. (2012). OWL 2 Web Ontology Language Primer, second edition. W3C.","https://www.w3.org/TR/owl2-primer/","Informed the inverse-property and property-chain explanations and the separation between explicit premises and logical consequences."),
        ("3","Harris and Seaborne (2013). SPARQL 1.1 Query Language. W3C.","https://www.w3.org/TR/sparql11-query/","Provided property path, inverse traversal, FILTER NOT EXISTS and aggregation semantics. The uncapped SELECT is the independent typed-path oracle."),
        ("4","NetworkX documentation. Shortest Paths.","https://networkx.org/documentation/stable/reference/algorithms/shortest_paths.html","Informed BFS for unit-cost edges and the all-pairs distance check. The small graph routines here are implemented in Python."),
        ("5","RDFLib documentation. Querying with SPARQL.","https://rdflib.readthedocs.io/en/stable/intro_to_sparql/","Guided RDF parsing, query execution and variable bindings for bound source occupations."),
        ("6","Lewis et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 33.","https://arxiv.org/abs/2005.11401","Motivated retrieval before generation. JobShield retrieves typed RDF facts and proof witnesses, with no dense retriever training."),
        ("7","Qwen Team. Qwen2.5-3B-Instruct-GGUF model card.","https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF","Supplied the instruction model and Q4_K_M CPU quantization. The 3B model card uses the Qwen Research license; weights are downloaded separately from the official revision."),
        ("8","llama-cpp-python. Getting started and chat completion API.","https://llama-cpp-python.readthedocs.io/en/latest/","Guided local model loading, chat template selection and explicit generation settings."),
        ("9","Streamlit documentation. Caching overview.","https://docs.streamlit.io/develop/concepts/architecture/caching","Informed resource caching for model and graph objects across UI reruns.")]
    for n,name,url,why in sources:
        story.append(P(esc("["+n+"] "+name)+"  "+link(url,"Source"),"small",True));story.append(P(why,"caption"))
    txt("The instructor’s AI-3001 project brief and Iteration 2 handout define the deliverables. The team’s Iteration 1 archive supplies the ontology, curated dataset, original visuals, queries and historical scripts. AI assistance supported implementation, prompt drafting, execution, semantic grading, documentation and synthetic narration. No team member’s authorship or repository activity is inferred from that assistance.")
    page("13  /  Team record","Contributions and demonstration")
    txt("AI-3001 requires each member to demonstrate their own work and link representative commits. The Iteration 1 report proposed responsibilities, but did not verify individual authorship. The table records only information supplied and checked by the team.")
    members=[]
    for m in meta["members"]:
        commits=m.get("representative_commits",[])
        members.append([m["name"]+" · "+m["roll"],m.get("username") or "Pending account",m.get("contribution") or "Awaiting the member’s verified account of work.",
                       P("<br/>".join(link(u,u.split("/")[-1][:12]) for u in commits) or "Pending commits","cell",True)])
    T(["Team member","GitHub","Verified contribution","Evidence"],members,[128,85,WIDTH-278,65])
    if repo:story.append(P("Repository  "+link(repo),"small",True))
    if commit:story.append(P("Code revision  "+link(repo.rstrip("/")+"/commit/"+commit,commit),"small",True))
    if video:story.append(P("Recorded demonstration  "+link(video),"small",True))
    if not final:txt("External publication is pending team account setup. The handoff includes a narrated recording of actual execution. The final submission needs an instructor-accessible recording URL, shared repository URL, submitted code SHA and each member’s verified account and contribution.")
    story.extend(screen_figure("08_evaluation","Figure 8. The running Streamlit evaluation view displays both model texts, their expected answer and RDF evidence for the chosen question.",height=270))
    page("Appendix A  /  SPARQL","Executed queries and results")
    txt("All twelve canonical query files ran against the unchanged 1,720-triple graph. The following pages reproduce the query bodies and a sample of actual results. Each row count refers to the complete output in evidence/verified/queries/. Unordered ties do not affect the reported row set.")
    T(["Query","Returned rows","Query","Returned rows"],[[x['file'][:2]+"  "+x['file'][3:-3].replace("_"," "),x['rows'],y['file'][:2]+"  "+y['file'][3:-3].replace("_"," "),y['rows']] for x,y in zip(val["queries"][:6],val["queries"][6:])],[WIDTH*.34,WIDTH*.16,WIDTH*.34,WIDTH*.16])
    sub("Shared prefix declarations")
    prefixes={"js":"https://jobshield.example.org/ontology#","occ":"https://jobshield.example.org/resource/occupation/","res":"https://jobshield.example.org/resource/","rdf":"http://www.w3.org/1999/02/22-rdf-syntax-ns#","rdfs":"http://www.w3.org/2000/01/rdf-schema#"}
    for key,uri in prefixes.items():story.append(P(f"PREFIX {key}: <{uri}>","code"))
    gaps()
    pic(BASE/"Results/GraphDB_Screenshots/09_query_06.png","Figure A1. Archived execution of the task–skill–occupation query in GraphDB. Q01's final correction was run locally. GraphDB screenshots are available for Q02–Q12.",height=220)
    def render_query(entry):
        filename=entry["file"]; f=BASE/"SPARQL_Queries"/filename
        body=[line for line in f.read_text().splitlines() if line.strip() and not line.strip().startswith(("#","PREFIX"))]
        textlines=[]
        for line in body:
            textlines.extend(textwrap.wrap(line,width=91,subsequent_indent="    ",replace_whitespace=False,drop_whitespace=False) or [""])
        sub("Q"+filename[:2]+"  /  "+filename[3:-3].replace("_"," "))
        code="<br/>".join(esc(x).replace(" ","&#160;") for x in textlines)
        box=Table([[P(code,"code",True)]],colWidths=[WIDTH],hAlign="LEFT",
                  style=[("BACKGROUND",(0,0),(-1,-1),colors.HexColor(PALE)),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)])
        story.append(box);gaps()
        rows=csvrows(SCRIPTS/"queries"/(filename[:-3]+".csv"))
        story.append(P(f"{entry['rows']} returned rows. First two rows of the rerun, in returned order.","caption"))
        widths=[WIDTH/len(rows[0])]*len(rows[0])
        if len(widths)==2 and any("task" in k.lower() for k in rows[0]):widths=[WIDTH*.65,WIDTH*.35]
        T(rows[0],rows[1:3],widths)
    for i in range(0,12,2):
        page("Appendix A  /  SPARQL",f"Queries {i+1:02} and {i+2:02}")
        for item in val["queries"][i:i+2]:render_query(item)
    story.append(NextPageTemplate("l"))
    for case in run["cases"]:
        cq=case["cq"]; review=grade[cq]
        # Preserve all words of both raw answers; split lengthy responses across continuation pages.
        a=chunks(case["A"]["answer"],950);b=chunks(case["B"]["answer"],950)
        for j in range(max(len(a),len(b))):
            page("Appendix B  /  Full paired responses",cq+(" · continued" if j else " · comparative evaluation"))
            if j==0:
                story.append(P(case["question"],"sub"))
            else:story.append(P("Continuation of the same generated response. Column order and grades are unchanged.","caption"))
            pair=lambda k:" / ".join("Yes" if review[arm][k] else "No" for arm in ("A","B"))
            headers=["CQ / question","Expected answer","LLM only (A)","KG-grounded (B)","Correct? A / B","Evidence? A / B"]
            widths=[81,137,202,205,60,LAND-685]
            question=case["question"] if j==0 else "continued"
            fields=[cq+" · "+question,expected(case) if j==0 else "",a[j] if j<len(a) else "",b[j] if j<len(b) else "",pair("correct"),pair("evidence")]
            story.append(table(headers,[fields],widths));gaps()
            if j==0:
                story.append(P("Assessment A · "+review["A"]["note"],"small"))
                story.append(P("Assessment B · "+review["B"]["note"],"small"))
                story.append(P("Full recorded wording; spacing normalized for print. “Evidence” reports an inspectable trace or verifiable source available for checking the question.","caption"))
    doc.build(story)
    return out

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--metadata",type=Path,default=ROOT/"report/submission.example.json")
    cli.add_argument("--final",action="store_true")
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    print(make(args.out,readj(args.metadata),args.final))
if __name__=="__main__":
    main()
