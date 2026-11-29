# JobShield KG — AI-3001 Iteration 1 submission

Team: **krr-51-jobshield_kg** | Section: **AI-C**
Afnan Bin Qamar Abbasi (24I-3139) and Hamza Sardar Khan (24I-0089)

## Contents (only Iteration 1 deliverables)
- `Dataset/` — selected source-backed O*NET occupation/task extracts, curated skill/capability annotations, and provenance/license notes. This is NOT the complete raw official O*NET archive.
- `Ontology/jobshield_ontology.ttl` — 16-class OWL/RDFS T-Box (Protégé).
- `RDF_Knowledge_Graph/` — asserted instances, asserted union, derived triples, combined demonstration graph.
- `SPARQL_Queries/` — 12 queries; **Query 01 has been corrected** so it no longer rebinds a variable.
- `Results/` — 12 saved CSV results, 3+ inference examples, graph statistics, and actual GraphDB/Protégé screenshot files.
- `Visualization/` — two readable overview diagrams (PNG).
- `Report/` — final progress PDF plus 15 competency questions and CQ-to-KG mapping (CSV/Markdown).

## Import into GraphDB
Use **only** `RDF_Knowledge_Graph/jobshield_reasoning_demo_all.ttl` to reproduce the screenshot-based demonstration. It already includes the separately generated 344 derived triples. With an explicit-only/empty ruleset, a `SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }` query returns **1,720**. A ruleset with automatic inference may return more. The asserted-only graph is `jobshield_combined.ttl` (**1,376** triples).

Queries are individual `.rq` files, ready to paste into GraphDB Workbench. The saved CSV results were tested against the combined demonstration Turtle graph. Screenshots `05_query_02.png` to `15_query_12.png` reflect actual GraphDB outputs for Queries 02–12. **No GraphDB Query 01 screenshot is provided**, because the user reported that the earlier query did not run; the corrected Query 01 was tested locally and returns 11 results. This meets the required minimum of 8 demonstrated queries without claiming unavailable evidence.

## Protégé
Open `Ontology/jobshield_ontology.ttl` for T-Box, or `RDF_Knowledge_Graph/jobshield_combined.ttl` to inspect schema and individuals. Original screenshots are in `Results/Protege_Screenshots/`.

## Inference honesty
`jobshield_derived_facts.ttl` contains new results absent from asserted instances: e.g. `hasCoreTask` => `hasTask`, `hasTask` inverse relation, `hasTask o taskNeedsSkill` property chain, plus the separately implemented >60% sampled-core-task threshold. Since they are materialized in the imported demo file, **do not claim GraphDB independently inferred these results in the screenshot session**. Read `Results/inference_examples.md`.

## Research boundaries and submission details
O*NET occupation/task text is source-backed. Task-skill mappings, core-sample flags and AI-overlap annotations are project-curated demonstrations and are not official exposure scores. Small sample: 11 occupations, 66 tasks; **1,376 asserted RDF triples**. The full O*NET archive and ESCO/Anthropic evidence were not incorporated; data are intentionally unchanged for this iteration.

The progress report has a proposed contribution split. Both members should verify that it represents their actual work before presenting it as fact in the viva. Academic contribution and comprehension are individual responsibilities.
