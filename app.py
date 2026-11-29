"""JobShield KG • the application reads the frozen graph and runs inference on the CPU."""
import json
from dataclasses import asdict
import pandas as pd
import streamlit as st
from jobshield.graph import BASE, ROOT, JS, KnowledgeGraph
from jobshield.retrieval import fetch
from jobshield.llm import LocalModel, MODEL

st.set_page_config(page_title="JobShield KG",page_icon="↗",layout="wide")
st.markdown("""<style>
.stApp {background:#f6f8f6;color:#172c32}
[data-testid="stSidebar"] {background:#eaf1ee;border-right:1px solid #c8d9d2}
.block-container {max-width:1100px;padding-top:2.3rem;padding-bottom:2rem}
h1,h2,h3 {color:#123d3b;letter-spacing:-.035em}
[data-testid="stMetric"] {border:1px solid #c8d9d2;background:white;border-radius:10px;padding:10px 16px}
[data-testid="stMetricValue"] {color:#155f53}
.stButton>button[kind=primary],.stFormSubmitButton>button[kind=primary]{background:#175f56;border-color:#175f56}
code {overflow-wrap:anywhere}
</style>""",unsafe_allow_html=True)

@st.cache_resource
def graph():
    return KnowledgeGraph()

@st.cache_resource
def local_model():
    return LocalModel()

kg=graph()
names={kg.label(r):r for r in kg.roles}
entry="Data Entry Keyers"
bi="Business Intelligence Analysts"

def select_role(title,key,initial=entry):
    opts=list(names)
    return names[st.selectbox(title,opts,index=opts.index(initial),key=key)]

def heading(title,caption):
    st.title(title)
    st.write(caption)

def stats(items):
    for c,(key,value) in zip(st.columns(len(items)),items):
        c.metric(key,value)

def archived(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))

def proof_panel(rows):
    for row in rows:
        with st.expander(f"{row['id']} · {row['fact']}",expanded=False):
            st.caption(row["method"])
            if row["note"]: st.write(row["note"])
            st.dataframe(pd.DataFrame([{"Layer":t["layer"],"RDF triple":t["display"]} for t in row["triples"]]),
                         hide_index=True,width="stretch")
            if row["sources"]:
                st.write("Occupational source records")
                for url in row["sources"]:
                    st.markdown(f"[{url}]({url})")

st.sidebar.title("JobShield KG")
st.sidebar.caption("Career & skills · AI-3001")
section=st.sidebar.radio("Workspace",["Overview","Ask the graph","Explore transitions","SPARQL & inference","Evaluation"])
st.sidebar.divider()
st.sidebar.caption("krr-51-jobshield_kg · AI-C")
if section=="Overview":
    heading("JobShield KG","Explore how sampled occupational tasks connect to skills, AI capabilities and other roles.")
    stats([("Occupations",len(names)),("Sampled tasks",len(set(kg.all.objects(None,JS.hasTask)))),
           ("Asserted triples",f"{len(kg.asserted):,}"),("Derived triples",len(kg.derived))])
    st.subheader("Occupation profile")
    role=select_role("Occupation","profile")
    hits,total,_=kg.exposure(role)
    st.write(f"**{kg.label(role)}** · {hits} of {total} sampled core tasks overlap a project-curated AI capability.")
    rows=[]
    for task in kg.tasks(role):
        rows.append({"Task":kg.label(task),"Core":task in kg.tasks(role,core=True),
                     "Capability":", ".join(map(kg.label,kg.objects(task,JS.hasCapability))),
                     "Skills":", ".join(map(kg.label,kg.objects(task,JS.taskNeedsSkill)))})
    st.dataframe(rows,width="stretch",hide_index=True)
    st.caption("O*NET supplies occupation and task text. The project supplies the sampled core flags, skill associations, related roles and AI-overlap rubric.")
elif section=="Ask the graph":
    heading("Ask the graph","Ask about a sampled occupation. Inspect the RDF evidence behind each generated answer.")
    with st.form("ask"):
        question=st.text_area("Question",value="Which skills are required by Business Intelligence Analysts but not by Data Entry Keyers?",height=85)
        submitted=st.form_submit_button("Retrieve and answer",type="primary")
    if submitted:
        ev=fetch(kg,question)
        record={"question":question,"evidence":asdict(ev),"context":ev.prompt_context()}
        if not ev.reason:
            try:
                with st.spinner("Reading the evidence and generating an answer…"):
                    record["generation"]=local_model().generate(question,ev)
            except (ImportError,OSError,ValueError,RuntimeError) as exc:
                record["error"]=str(exc)
        st.session_state["last_answer"]=record
    if "last_answer" in st.session_state:
        rec=st.session_state["last_answer"]
        st.caption("Answered question · "+rec["question"])
        ev=rec["evidence"]
        if ev["reason"]:
            st.info(ev["reason"])
            st.caption("Retrieval stopped before model generation.")
        else:
            if "generation" in rec:
                gen=rec["generation"]
                st.subheader("Model answer")
                if gen["invalid_ids"] or gen.get("missing_ids") or not gen["valid_ids"]:
                    st.warning("The model’s citations do not cover every retrieved record. Inspect the answer against the graph evidence.")
                else:
                    st.caption("Every retrieved record has a valid citation. Open the evidence to check the claims.")
                if gen.get("missing_source_urls"):
                    st.warning("The generated explanation omitted the source URL. The evidence record below contains the source and its annotation scope.")
                if gen["finish_reason"]=="length":
                    st.warning("The response reached its output limit and may be incomplete.")
                st.write(gen["answer"])
                st.caption(f"{MODEL} · {gen['seconds']:.1f} s · {len(ev['rows'])} evidence record(s)")
            elif "error" in rec:
                st.error(rec["error"])
            st.subheader("Graph evidence")
            proof_panel(ev["rows"])
            with st.expander("Exact context passed to the model" if "generation" in rec else "Retrieved context"):
                st.code(rec["context"],language=None,wrap_lines=True)
            st.download_button("Download evidence trace",json.dumps(rec,ensure_ascii=False,indent=2),file_name="jobshield-answer.json")
elif section=="Explore transitions":
    heading("Explore transitions","Follow directed career links and inspect the task–skill paths connecting two roles.")
    col1,col2=st.columns(2)
    with col1: a=select_role("From occupation","source")
    with col2: b=select_role("To occupation","target",bi)
    if a==b:
        st.info("Choose two different occupations to compare.")
        st.stop()
    missing=sorted(map(kg.label,kg.required(b)-kg.required(a)))
    witnesses=list(kg.bridges(a,b)); path=kg.routes(a).get(b)
    stats([("Task–skill paths",len(witnesses)),("Missing target skills",len(missing)),("Directed hops",len(path)-1 if path else "No route")])
    st.subheader("Shortest directed route")
    st.write(" → ".join(map(kg.label,path)) if path else "No directed related-occupation route connects these roles in the sample.")
    st.subheader("Task–skill witnesses")
    if witnesses:
        st.dataframe([{"Source task":kg.label(t),"Task skill":kg.label(s),"Required by":kg.label(target)} for t,s,target,_ in witnesses],
                     width="stretch",hide_index=True)
        with st.expander("Inspect the three edges of each witness"):
            for t,s,target,triples in witnesses:
                st.write(f"**{kg.label(s)}**")
                st.code("\n".join(kg.trace(tr)["display"] for tr in triples),language=None,wrap_lines=True)
    else: st.write("No source-task skill is required by this target in the curated mapping.")
    st.subheader("Target skills missing from the source role")
    st.write(" · ".join(missing) if missing else "The source role covers all listed target requirements.")
    with st.expander("Rank reachable transitions"):
        st.caption("Sort by fewer missing requirements, greater target coverage, fewer hops, then role name.")
        st.dataframe([{"Target":r["target"],"Missing":len(r["missing"]),"Coverage":f"{r['coverage']:.0%}","Hops":r["hops"]} for r in kg.ranking(a)],hide_index=True,width="stretch")
elif section=="SPARQL & inference":
    heading("SPARQL & inference","Run the submitted queries against the asserted graph or the graph with materialized rules.")
    layers={"Asserted + derived":kg.all,"Asserted only":kg.asserted}
    layer=st.radio("Graph layer",list(layers),horizontal=True)
    queries=sorted((BASE/"SPARQL_Queries").glob("*.rq"))+[ROOT/"queries/transition_witnesses.rq"]
    f=st.selectbox("Query",queries,index=5,format_func=lambda p:p.stem)
    query=f.read_text(encoding="utf-8")
    bind={}
    if f.parent.name=="queries": bind["start"]=select_role("Source occupation","sparql_source")
    with st.expander("SPARQL text"): st.code(query,language="sparql")
    results=layers[layer].query(query,initBindings=bind)
    df=pd.DataFrame([[str(v) if v is not None else "" for v in row] for row in results],columns=list(map(str,results.vars)))
    st.caption(f"{len(df)} result rows · {len(layers[layer]):,} triples in the selected layer")
    st.dataframe(df,width="stretch",hide_index=True)
    st.subheader("Inspect a rule")
    selected=st.selectbox("Rule",["RDFS subproperty","OWL inverse","OWL property chain","Project >60% threshold"])
    question={"RDFS subproperty":"Which inferred membership links follow from the subproperty for Data Entry Keyers?",
              "OWL inverse":"Which inverse task links exist for Data Entry Keyers?",
              "OWL property chain":"Which skills can we infer by the property chain for Data Entry Keyers?",
              "Project >60% threshold":"Which HighExposure occupations exceed 60%?"}[selected]
    proof_panel(fetch(kg,question).rows[:1])
    if selected=="OWL property chain":
        from rdflib import OWL
        from rdflib.collection import Collection
        head=kg.schema.value(JS.hasTaskSkill, OWL.propertyChainAxiom)
        st.write("Ordered schema chain · "+" → ".join(kg.compact(p) for p in Collection(kg.schema,head)))
elif section=="Evaluation":
    heading("Comparative evaluation","Inspect both original model responses, the independent expected answer and the evidence for each question.")
    runfile=ROOT/"evaluation/paired_run.json"
    if not runfile.exists():
        st.info("Run the paired evaluation using the README instructions."); st.stop()
    run=archived("evaluation/paired_run.json")
    reviewfile=ROOT/"evaluation/assessment.json"
    if reviewfile.exists():
        from evaluation.review import checked_reviews
        try: reviews=checked_reviews(run,archived("evaluation/assessment.json"))
        except ValueError: reviews={}
    else: reviews={}
    if reviews:
        stats([("LLM only · correct",f"{sum(r['A']['correct'] for r in reviews.values())}/10"),
               ("KG-grounded · correct",f"{sum(r['B']['correct'] for r in reviews.values())}/10"),
               ("Grounded traces",sum(r["B"]["evidence"] for r in reviews.values()))])
    record=st.selectbox("Competency question",run["cases"],format_func=lambda x:x["cq"]+" · "+x["question"].split("?")[0])
    st.write(record["question"])
    with st.expander("Verified expected answer"):
        st.json(record["expected"])
    for c,key,name in zip(st.columns(2),["A","B"],["LLM only","KG-grounded"]):
        with c:
            st.subheader(name)
            if reviews:
                r=reviews[record["cq"]][key]
                st.caption(("Correct" if r["correct"] else "Incorrect")+" · "+r["note"])
            st.write(record[key]["answer"])
    with st.expander("Retrieved evidence IDs"):
        for row in record["retrieved"]["rows"]: st.write(f"**{row['id']}** · {row['fact']}")
