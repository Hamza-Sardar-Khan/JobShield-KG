# JobShield KG

**AI-3001, AI-C · krr-51-jobshield_kg · Hamza Sardar Khan (24I-0089) and Afnan Bin Qamar Abbasi (24I-3139).** A local, evidence-grounded application for inspecting occupational tasks, AI-capability overlap and skill transitions. The default setup needs a CPU and a one-time model download. No service account or API key is needed.

## Start on Windows

1. Extract the project and open a PowerShell window inside the folder containing `app.py`.
2. Install 64-bit Python 3.11 or 3.12. The pinned llama-cpp-python build may need **Visual Studio Build Tools**, with Desktop development with C++ and the Windows SDK. Open the developer PowerShell if the compiler is not found. On Linux, install a C/C++ compiler and CMake if pip needs to compile it. This project was run on Linux, Python 3.12, CPU. Allow about 2.11 GB for the GGUF download, additional space for packages and at least 4 GB of free RAM for the model and application (8 GB or more total system RAM recommended).
3. Double-click <code>START_WINDOWS.bat</code> to install the dependencies, verify the model and launch the app. To do these steps individually, run the commands below. Explicit interpreter paths also work if PowerShell disallows environment activation.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.fetch_model
.\.venv\Scripts\python.exe -m scripts.verify
.\.venv\Scripts\python.exe -m streamlit run app.py
~~~

Open the local address printed by Streamlit. For macOS/Linux use `python3 -m venv .venv` and substitute `.venv/bin/python` for the Windows interpreter. To force gcc on Linux systems that default to a missing compiler, set `CC=gcc CXX=g++` for the installation command. The optional `.env.example` documents shell environment overrides. There is no secret to configure; the app reads variables exported by the shell. The pinned model is fetched from its official revision and verified against its published SHA-256. Later sessions can run offline.

## Prepare and verify the data

The authoritative input is already prepared under `iteration1/`. It includes all 67 files in the final Iteration 1 hand-in. The app reads the schema, asserted instances and separate derived triples; the two premerged Turtle files are independent cross-checks. The local occupational/task extracts and curated mappings are in `iteration1/Dataset/`. Each row preserves its source or annotation scope. The official upstream release is linked in the provenance notes. Do not run old build scripts inside the snapshot.

~~~bash
python -m scripts.verify
python -m scripts.rebuild
python -m unittest discover -s tests
~~~

The first command checks the input fingerprints, compares RDF graphs up to blank-node renaming, reruns all 12 final SPARQL queries, checks each skill gap against the CSVs and compares every directed shortest path with an independent all-pairs algorithm. It writes new output to `build/validation/`. The second command runs the recovered historical builders in a temporary directory and compares all five Turtle graphs. The final archive's corrected query 01 is the authoritative version. Historical scripts and their original dependencies are preserved in `legacy/`.

## Run the app during the viva

| View | Try this | What to inspect |
|---|---|---|
| Overview | Change the occupation | Sampled task statements, capabilities, skill labels, overlap numerator and denominator |
| Explore transitions | Data Entry Keyers → Business Intelligence Analysts; then change the target to Human Resources Specialists | Open path edges; distinguish a task-level bridge skill from a target-only skill. Follow the directed shortest route and open the ranking. |
| Ask the graph | “Which skills do Technical Writers require?” or “What source supports task 2 for Technical Writers?” | New RDF retrieval, local model answer, evidence IDs, stored triples, external occupational source and exact model context |
| Ask the graph | “What salary will Data Entry Keyers earn next year?” | Insufficient evidence; generation is skipped |
| SPARQL & inference | Try Q06; select Q10 first on asserted-only, then on asserted + derived | Full query and rows; the rule inspector shows explicit premises and derived facts |
| Evaluation | Pick CQ01, CQ03 and CQ12 | Actual answers in both settings, gold reference, per-answer grades and evidence |

**Reasoning.** Task paths traverse occupation → task → skill ← target occupation. BFS follows directed, curated related-occupation edges with deterministic lexical tie-breaking. Rank only reachable targets, by fewer missing required skills, greater target-skill coverage, fewer hops, then the role label. This ranking is a heuristic scoring rule for the finite dataset. The ontology is unchanged.

**KG-RAG.** Natural-language questions bind named graph entities to supported intent families. The retrieval layer returns result projections plus genuine N3 triples, assertion layers and per-record source provenance. The LLM sees all projected results and a bounded witness excerpt per record. The UI displays the full proof and flags unresolved citations, missing evidence IDs and responses that reach their token limit. Those checks verify identifier existence only. Users can compare the text with the actual evidence. Unsupported domains, incomplete comparisons or missing role bindings produce a retrieval message.

## Reproduce the comparison

~~~bash
python -m scripts.evaluate --out build/new_run.json
python -m evaluation.review
~~~

The first command generates 20 fresh responses using the same pinned CPU model and alternating arm order. Choose a fresh path to preserve prior runs. It works outside Streamlit. The second command verifies the stored assessments against the exact released prompts, gold data and response texts and regenerates the CSV and scores for the released run. To grade a new run, apply `evaluation/protocol.md` to both arms and store new per-answer fingerprints using `evaluation.review.fingerprint`. Identical settings can yield different text across builds or hardware. The raw JSON includes model revision, prompt text, generated text, cited IDs, stopping reasons, token counts, runtime, timings and retrieved graph records. The initial development run is in `evaluation/pilot/`. The previous 0/10 versus 6/10 release is preserved in `evaluation/previous_release/`. The current run uses the pinned 3B model with identical settings in both arms. Prompts request complete, cited facts. The recorded model response is retained verbatim and graded directly.

## Repository map

| Path | Contents |
|---|---|
| `iteration1/`, `legacy/Scripts/` | Final hand-in, archived visual evidence, canonical dataset and ontology, recovered original build/query/test/document scripts |
| `jobshield/graph.py`, `jobshield/retrieval.py` | RDF layers, paths, ranking, binding, evidence records and abstention |
| `jobshield/llm.py`, `app.py` | Pinned model, prompts, runtime settings, five Streamlit views |
| `queries/`, `scripts/`, `tests/` | Unbounded multi-hop SPARQL, executable validation, model downloader, report generator, tests |
| `evaluation/` | Independent expectations, evaluation protocol, raw responses, semantic grades, CSV and summary |
| `evidence/verified/`, `evidence/screens/` | All-pairs outputs, rerun CSVs, validations and live application captures |
| `report/`, `SUBMISSION.md` | Publication metadata example, finalization steps, member verification, live demo checklist |

## Sources and scope

The original O*NET source and license are in `iteration1/Dataset/DATA_PROVENANCE_AND_LICENSE.md`. O*NET supports occupation and task text; the project supplies the core sample, AI-overlap flags, task/role skills and transition edges. No personal employment forecast can be drawn from this classroom sample. Implementation references and their specific uses appear in the consolidated report. Core sources include [SPARQL 1.1](https://www.w3.org/TR/sparql11-query/), the [OWL 2 Primer](https://www.w3.org/TR/owl2-primer/), [Lewis et al.](https://arxiv.org/abs/2005.11401), [RDFLib](https://rdflib.readthedocs.io/en/stable/intro_to_sparql/), [Qwen's model card](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF), [llama-cpp-python](https://llama-cpp-python.readthedocs.io/en/latest/) and [Streamlit](https://docs.streamlit.io/develop/concepts/architecture/caching). AI assistance was used to implement and test the application, prepare the evaluation review and produce documentation and the narrated recording. Each member must verify, understand and defend their own work.

## Reliability revision

The application now uses Qwen2.5-3B-Instruct Q4_K_M, a 1,400-token response budget and explicit route endpoints. The common prompt requests one cited bullet for each complete result record. A citation audit reports missing IDs and unknown IDs without changing the generated text. This check measures evidence coverage; readers still inspect semantic accuracy. The 3B model has the Qwen Research license described in the linked official model card. The download is about 2.11 GB and is kept outside Git.

The historical runs, their assessments and original prompts are retained. See `evaluation/protocol.md` for the limitations of tuning on the same ten questions. Additional role profiles and paraphrases are checked against independent CSV references. These are further development checks and may reveal bugs to fix. Run them with a new output path using `python -m scripts.check_unseen --out build/unseen_run.json`. This is a separate check from the ten-question paired score.

The revised recorded comparison scored 0/10 for the model-only condition and 10/10 for the grounded condition, with complete evidence-ID coverage. The model-only answers abstained and neither arm contained an unsupported material claim under the review protocol. These ten questions informed development; the score is not a claim about arbitrary questions. The older 0/10 versus 6/10 release is preserved for comparison.

Additional validation returned 4/5 completely correct supported answers and refused 3/3 unsupported requests before generation. A Human Resources routing bug found during this check was fixed with a word-boundary rule and a regression test. One source-question response still omitted the URL and annotation explanation even though both were in its evidence record. The app flags a missing source URL. Read the complete graph trace to inspect that case.
