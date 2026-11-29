"""Finite intent routing with query-time entity binding, RDF proofs, and abstention."""
import re
from collections import defaultdict
from fractions import Fraction
from rdflib import RDF, RDFS, OWL
from rdflib.namespace import DCTERMS
from .graph import Evidence, JS

ALIASES = {
    "43-9021.00": ["data entry", "data entry keyer"],
    "43-3031.00": ["bookkeeping", "bookkeeper", "bookkeepers", "accounting clerk"],
    "43-6014.00": ["secretaries", "administrative assistant", "administrative assistants"],
    "43-4051.00": ["customer service", "customer service representative"],
    "15-2051.01": ["business intelligence analyst", "bi analyst", "bi analysts", "data analyst", "data analysts"],
    "15-1252.00": ["software developer", "software engineer"],
    "13-1161.00": ["market research analyst", "market research analysts"],
    "27-3042.00": ["technical writer"], "15-1232.00": ["computer user support", "it support"],
    "13-1071.00": ["human resources specialist", "hr specialist", "hr specialists"],
    "13-1151.00": ["training and development specialist", "training specialist"],
}


def norm(value):
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def matches(kg, q):
    text = " " + norm(q) + " "
    found = []
    for role in kg.roles:
        code = str(kg.all.value(role, JS.socCode))
        labels = [kg.label(role), code, *ALIASES.get(code, [])]
        positions = [text.find(" " + norm(label) + " ") for label in labels]
        valid = [p for p in positions if p >= 0]
        if valid:
            found.append((min(valid), role))
    return [r for _, r in sorted(found)]


def labels(kg, items):
    return ", ".join(sorted(map(kg.label, items)))


def route(q):
    t = norm(q)
    if re.search(r"\b(salary|salaries|wage|wages|pay|paid|earn|earnings|guarantee|vacancy|vacancies|unemployment|forecast|job loss|job losses|hiring|fired|replace|replaced|layoff|risk of losing|probability|likelihood|medical advice)\b", t):
        return ""
    if re.search(r"missing|skill gap|but not|lack|still need|need to (learn|acquire)|do i need to learn", t):
        return "gap"
    if re.search(r"\b(why|explain)\b",t) and re.search(r"overlap|expos",t):
        return "explain_exposure"
    if re.search(r"shortest|fewest hops|shortest route|^can .* reach |^is there a (directed )?(route|path) (from|between) ", t):
        return "shortest"
    if re.search(r"rank.*transition|best transition|closest (role|career)|recommend.*(role|transition)|rank.*career", t):
        return "rank"
    if re.search(r"reachable|reached|one or more|can i reach|can .* reach|related occupation", t):
        return "reachable"
    if re.search(r"mean|average|lowest", t) and re.search(r"famil(y|ies)", t):
        return "families"
    if "high exposure" in t or "highexposure" in t or ("60" in t and "more than" in t):
        return "high"
    if re.search(r"subproperty|sub property|inferred.*membership",t):
        return "membership"
    if re.search(r"inverse|reverse ownership|task to occupation",t):
        return "inverse"
    if re.search(r"chaining|property chain|hastaskskill|inferred.*skill|skills.*infer",t):
        return "chain"
    if re.search(r"\bsource\b|\bprovenance\b|\bevidence url\b",t):
        return "source"
    if re.search(r"parent class|subclass|skill hierarchy",t):
        return "hierarchy"
    if "skill categor" in t or "grouped under" in t:
        return "category"
    if re.search(r"other occupations|other roles|other jobs|which (occupations|roles).*require skills",t):
        return "others"
    if "transition" in t or "bridge" in t or "transfer" in t:
        return "bridge"
    if re.search(r"capabilit|data processing|data validation",t) and "task" in t and not re.search(r"share|how many|overlap|percent",t):
        return "capability"
    if re.search(r"overlap|exposure|exposed",t):
        return "exposure"
    if "skill" in t and re.search(r"require|needed|need|what skills|list.*skills",t):
        return "skills"
    if "task" in t and re.search(r"core|which tasks|what tasks|list.*tasks",t):
        return "tasks"
    return ""


def fetch(kg, question):
    intent = route(question)
    roles = matches(kg, question)
    t = norm(question)
    e = Evidence(intent, "JobShield finite Iteration 1 sample. Each record has an RDF proof; labels are project-scoped.")
    def refuse(reason):
        e.reason = reason
        return e
    if not intent:
        return refuse("Insufficient graph evidence. Ask about sampled tasks, skills, transitions, role families or curated AI overlap.")
    if intent in {"high", "exposure"}:
        thresholds = re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", question.lower())
        if thresholds and re.search(r"more than|above|over |at least|below|under|less than|greater than", t):
            if intent != "high" or thresholds != ["60"] or re.search(r"at least|under|less than|below",t):
                return refuse("This interface supports the strict HighExposure rule (>60%) and exact-percentage queries. Rephrase the requested comparison.")
        if not roles and not re.search(r"which (occupations|roles|jobs)|for each|all (occupations|roles|jobs)|by (role|occupation)|highexposure occupations|high exposure occupations",t):
            return refuse("Name a sampled occupation, or request the overlap shares for all occupations.")
    two = {"gap", "bridge", "shortest"}
    global_intents = {"high", "families", "hierarchy", "category", "exposure"}
    max_roles = 2 if intent in two else 1
    if len(roles) > max_roles:
        return refuse("Please ask about one relationship at a time and name its source and target.")
    if not roles and intent not in global_intents:
        return refuse("Please name a sampled occupation. This question needs a role to retrieve graph evidence.")
    if intent in two and len(roles) != 2:
        return refuse("This comparison needs two distinct occupations in the graph. Name both roles or use the transition explorer.")
    role = roles[0] if roles else None
    if role:
        e.scope += " Role: " + kg.label(role) + "."
    if intent in two:
        # In “X requires ... but not Y”, X is target. Natural-language “from A to B” uses A as source.
        source, target = roles
        if intent == "gap" and ("but not" in t or ("missing from" in t and t.find("missing from")>t.find(norm(kg.label(roles[0])))>=0) or ("absent from" in t and t.find("absent from")>t.find(norm(kg.label(roles[0])))>=0)):
            source, target = target, source
        e.scope += f" Source: {kg.label(source)}. Target: {kg.label(target)}."
        if intent == "gap":
            left, right = kg.required(source), kg.required(target)
            triples = [(owner, JS.requiresSkill, s) for owner, skills in [(source,left),(target,right)] for s in sorted(skills)]
            gap = right - left
            fact = f"Target-only required skills ({len(gap)}): {labels(kg, gap) or 'none'}."
            e.add(kg, fact, triples, "set difference", "Absence is scoped to the two complete curated required-skill lists.")
        elif intent == "shortest":
            paths = kg.routes(source)
            add_path(kg, e, paths[target]) if target in paths else e.add(kg, "No directed route in the sampled graph.", list(kg.instances.triples((None,JS.relatedOccupation,None))), "exhaustive reachability")
        else:
            groups = defaultdict(list)
            for task, skill, _, proof in kg.bridges(source, target):
                groups[skill].append((task, proof))
            for skill, items in sorted(groups.items(),key=lambda item:kg.label(item[0])):
                descriptions = " | ".join(kg.label(task) for task, _ in items)
                e.add(kg, f"{kg.label(skill)} links source to target via {descriptions}", [tr for _,proof in items for tr in proof], "three-edge traversal")
    elif intent in {"reachable","rank"}:
        if intent == "reachable":
            for path in sorted(kg.routes(role).values(), key=lambda p:(len(p),kg.label(p[-1]))):
                add_path(kg, e, path)
        else:
            by_label = {kg.label(r): r for r in kg.roles}
            for n,row in enumerate(kg.ranking(role),1):
                target = by_label[row["target"]]
                path = [by_label[v] for v in row["path"]]
                triples = path_proof(path) + [(r,JS.requiresSkill,s) for r in (role,target) for s in sorted(kg.required(r))]
                e.add(kg,f"{n}. {row['target']}: {len(row['missing'])} missing; {row['coverage']:.0%} covered; {row['hops']} hops.",triples,"heuristic ranking","Eligible targets are graph-reachable.")
    elif intent == "others":
        by_other = defaultdict(list)
        for _, _, other, proof in kg.bridges(role):
            by_other[other].extend(proof)
        for other, proofs in sorted(by_other.items(),key=lambda item:kg.label(item[0])):
            e.add(kg, kg.label(other), proofs, "three-edge traversal")
    elif intent in {"high", "families", "exposure"}:
        exposure_records(kg,e,intent,role,question)
    elif intent in {"membership","inverse","chain"}:
        inference_records(kg,e,intent,role)
    elif intent in {"capability","tasks","skills","source"}:
        role_records(kg,e,intent,role,question)
    elif intent == "hierarchy":
        for kind in (JS.EssentialSkill,JS.TechnicalSkill,JS.TransferableSkill):
            for parent in kg.objects(kind,RDFS.subClassOf):
                e.add(kg, f"{kg.label(kind)} has parent {kg.label(parent)}.", [(kind,RDFS.subClassOf,parent)], "schema")
    elif intent == "category":
        cats = [c for c in kg.instances.subjects(RDF.type,JS.SkillCategory) if norm(kg.label(c)) in t.split()]
        if not cats:
            return refuse("Name a skill category represented in the graph.")
        for r in ([role] if role else kg.roles):
            witnesses = [(task,sk,c) for task in kg.tasks(r) for sk in kg.objects(task,JS.taskNeedsSkill)
                         for c in kg.objects(sk,JS.hasSkillCategory) if c in cats]
            if witnesses:
                proof = [tr for task,sk,c in witnesses for tr in (kg.member(r,task),(task,JS.taskNeedsSkill,sk),(sk,JS.hasSkillCategory,c))]
                e.add(kg,kg.label(r),proof,"category traversal")
    elif intent == "explain_exposure":
        hits,total,proof = kg.exposure(role)
        e.add(kg,f"{kg.label(role)} has {hits} of {total} sampled core tasks with curated overlap.",proof,"core-task count")
        for task in kg.tasks(role,core=True):
            triples = [kg.member(role,task)]
            details = []
            for cap in kg.objects(task,JS.hasCapability):
                flag = kg.all.value(cap,JS.aiOverlap)
                triples.extend([(task,JS.hasCapability,cap),(cap,JS.aiOverlap,flag)])
                details.append(f"{kg.label(cap)} (overlap={str(flag)})")
            e.add(kg,kg.label(task)+" — "+", ".join(details),triples,"explicit capability and curated flag")
    if not e.rows and not e.reason:
        e.reason = "The graph returned no matching evidence for this question or binding."
    return e


def path_proof(path):
    return [(a,JS.relatedOccupation,b) for a,b in zip(path,path[1:])]


def add_path(kg,e,path):
    e.add(kg, f"Directed route from {kg.label(path[0])} to {kg.label(path[-1])}: " + " → ".join(map(kg.label,path)), path_proof(path), "directed shortest path")


def exposure_records(kg,e,intent,role,question):
    family_rows = defaultdict(list)
    percent_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)",question.lower())
    candidates = [role] if role else list(kg.roles)
    if intent=="exposure" and ("rank" in question.lower() or "each role" in question.lower()):
        candidates.sort(key=lambda r:(-Fraction(*kg.exposure(r)[:2]),kg.label(r)))
    for r in candidates:
        hits,total,proof = kg.exposure(r)
        if not total:
            continue
        share = Fraction(hits,total)
        if intent == "high":
            if share <= Fraction(3,5):
                continue
            proof.append((r,RDF.type,JS.HighExposureOccupation))
        elif intent == "families":
            fam = kg.all.value(r,JS.inFamily)
            family_rows[fam].append((share,kg.label(r),proof+[(r,JS.inFamily,fam)]))
            continue
        elif percent_match and share != Fraction(percent_match.group(1))/100:
            continue
        e.add(kg,f"{kg.label(r)}: {hits}/{total} sampled core tasks overlap ({float(share):.2%}).", proof,
              "strict >60% project rule" if intent=="high" else "distinct core-task count")
    for fam,items in sorted(family_rows.items(),key=lambda x:kg.label(x[0])):
        items.sort(key=lambda x:(x[0],x[1]))
        mean = sum(x[0] for x in items)/len(items)
        names = " | ".join(f"{name} ({float(val):.2%})" for val,name,_ in items[:3])
        e.add(kg,f"{kg.label(fam)}: mean {float(mean):.2%}; lowest available: {names}.",
              [tr for _,_,proof in items for tr in proof],"unweighted mean of role shares and rank")


def inference_records(kg,e,intent,role):
    if intent == "chain":
        skills = kg.objects(role,JS.hasTaskSkill)
        for skill in skills:
            proofs = [(role,JS.hasTaskSkill,skill)]
            for task in kg.tasks(role):
                if (task,JS.taskNeedsSkill,skill) in kg.instances:
                    proofs.extend([kg.member(role,task),(task,JS.taskNeedsSkill,skill)])
            e.add(kg, kg.label(skill), proofs, "hasTask / taskNeedsSkill ⇒ hasTaskSkill")
        return
    for task in kg.tasks(role, core=intent=="membership"):
        if intent=="membership":
            result=(role,JS.hasTask,task)
            if result in kg.asserted or result not in kg.derived:
                continue
            proof=[kg.member(role,task),(JS.hasCoreTask,RDFS.subPropertyOf,JS.hasTask), result]
            rule="RDFS subproperty"
        else:
            result=(task,JS.taskOfOccupation,role)
            proof=[kg.member(role,task),(JS.hasTask,OWL.inverseOf,JS.taskOfOccupation),result]
            if kg.member(role,task)[1]==JS.hasCoreTask:
                proof.extend([(JS.hasCoreTask,RDFS.subPropertyOf,JS.hasTask),(role,JS.hasTask,task)])
            rule="OWL inverse"
        stmt = kg.compact(result[0])+" "+kg.compact(result[1])+" "+kg.compact(result[2])
        e.add(kg,stmt,proof,rule,kg.label(task))


def role_records(kg,e,intent,role,question):
    t = norm(question)
    if intent=="skills":
        for s in sorted(kg.required(role),key=kg.label):
            e.add(kg,kg.label(s),[(role,JS.requiresSkill,s)],"curated role requirement")
        return
    caps = [c for c in kg.instances.subjects(RDF.type,JS.AICapability) if norm(kg.label(c)) in t]
    if intent=="capability" and not caps:
        e.reason="Please name a represented capability, such as Data Processing."
        return
    numbered = re.search(r"(?:task|/)\s*#?\s*0?([1-9]\d*)\b",question.lower())
    if intent=="source" and not numbered:
        e.reason="Name the local task number and occupation, for example task 2 for Data Entry Keyers."
        return
    for task in kg.tasks(role,core="core" in t.split()):
        if numbered and int(kg.all.value(task,JS.taskOrder))!=int(numbered.group(1)):
            continue
        proof=[kg.member(role,task),(task,RDFS.label,kg.all.value(task,RDFS.label))]
        if intent=="source":
            src=kg.all.value(task,JS.evidencedBy); url=kg.all.value(src,DCTERMS.identifier)
            assess=kg.all.value(task,JS.hasAssessment); basis=kg.all.value(assess,JS.assessmentBasis)
            proof.extend([(task,JS.evidencedBy,src),(src,DCTERMS.identifier,url),(task,JS.hasAssessment,assess),(assess,JS.assessmentBasis,basis)])
            fact=f"{kg.label(task)} Graph evidence source: {url}. The AI annotation is project-curated. Basis: {basis}"
        elif intent=="capability":
            selected=[c for c in kg.objects(task,JS.hasCapability) if c in caps]
            if not selected:
                continue
            skills=kg.objects(task,JS.taskNeedsSkill)
            proof.extend((task,JS.hasCapability,c) for c in selected)
            proof.extend((task,JS.taskNeedsSkill,s) for s in skills)
            fact=f"{kg.label(task)} Capability: {labels(kg,selected)}. Supporting skills: {labels(kg,skills)}."
        else:
            fact=kg.label(task)
        e.add(kg,fact,proof,"explicit task record")
