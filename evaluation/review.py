"""Keep manual semantic assessments bound to the model responses they examined."""
import csv
import hashlib
import json
from jobshield.graph import ROOT

def fingerprint(case,arm):
    text=json.dumps([case["cq"],case["question"],case["expected"],case[arm]["messages"],case[arm]["answer"]],
                    sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def checked_reviews(run,assessment):
    if set(assessment)!={c["cq"] for c in run["cases"]}:
        raise ValueError("Assessment case IDs do not match this run.")
    for c in run["cases"]:
        for arm in ("A","B"):
            row=assessment[c["cq"]][arm]
            if row["fingerprint"]!=fingerprint(c,arm):
                raise ValueError("Assessment is for different outputs: "+c["cq"]+"/"+arm)
            for field in ("correct","evidence","unsupported"):
                if type(row[field])!=bool: raise ValueError("Missing binary grade: "+field)
            if not row["note"].strip(): raise ValueError("Missing rationale")
    return assessment

def summarize(run,reviews):
    reviews=checked_reviews(run,reviews)
    return {arm:{k:sum(r[arm][k] for r in reviews.values()) for k in ("correct","evidence","unsupported")} |
                {"valid_inline_id":sum(bool(c[arm]["valid_ids"]) for c in run["cases"]),
                 "invalid_inline_id":sum(bool(c[arm]["invalid_ids"]) for c in run["cases"]),
                 "complete_citation_coverage":sum(bool(c[arm]["valid_ids"]) and
                     not c[arm]["invalid_ids"] and not c[arm].get("missing_ids",[])
                     for c in run["cases"])}
            for arm in ("A","B")}

def export(directory):
    run=json.loads((directory/"paired_run.json").read_text(encoding="utf-8"))
    rev=checked_reviews(run,json.loads((directory/"assessment.json").read_text(encoding="utf-8")))
    with (directory/"comparison.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.writer(f)
        writer.writerow(["CQ / question","Expected answer","LLM only","KG-grounded","Correct A / B","Evidence available A / B","Unsupported A / B","Assessment A","Assessment B"])
        def pair(record,key):
            return " / ".join("Yes" if record[arm][key] else "No" for arm in ("A","B"))
        for case in run["cases"]:
            row=rev[case["cq"]]
            writer.writerow([case["cq"]+" "+case["question"],json.dumps(case["expected"],ensure_ascii=False),
                             case["A"]["answer"],case["B"]["answer"],pair(row,"correct"),pair(row,"evidence"),pair(row,"unsupported"),row["A"]["note"],row["B"]["note"]])
    (directory/"scores.json").write_text(json.dumps(summarize(run,rev),indent=2),encoding="utf-8")
if __name__=="__main__":
    export(ROOT/"evaluation")
