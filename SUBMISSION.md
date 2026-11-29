# Team handoff and submission

The course deadline is **Sunday, 29 November 2026, 11:55 PM Pakistan time**. Classroom takes one consolidated PDF per team. The shared GitHub repository stores the software and evidence. The 3–5 minute recording needs an external link accessible to the instructor. A configured laptop is required for the viva.

The reliability revision uses the 3B local model (about 2.11 GB for the separate download). If the earlier 1.5B model is already downloaded, the model downloader fetches and verifies the new filename. Saved earlier evaluation runs remain available under evaluation/previous_release/ and evaluation/pilot/.

If you already pushed the first release, use the updated GitHub kit's update commands in START_HERE.md. They apply the changes after checking the earlier file fingerprints and retain the existing commits. After all updates, collect the new submission SHA and rebuild the PDF.

## 1. Work in one repository

1. Hamza and Afnan each create their own GitHub account. One creates `JobShield-KG` and adds the other through **Settings → Collaborators**. Both clone the same repository and configure their own Git identity.
2. Use the complete package as a working copy. Agree on components to inspect, test, improve and explain. A possible split is Hamza for frozen-graph verification, SPARQL, traversal and ranking; Afnan for retrieval, model integration, UI and evaluation. This is a suggested division of work. The final contribution table must reflect what each member actually does.
3. On each computer, use GitHub Desktop: sign in with that member’s GitHub account, select **File → Clone repository**, and select the shared project. Copy the contents of the extracted `JobShield-KG` folder into the local clone; the handoff's adjacent PDF and MP4 are separate. Before a new work session choose **Fetch origin** and pull the team's latest changes. After testing a real change, select only that change in **Changes**, write a message describing it, choose **Commit to main** (or a feature branch), and **Push origin**. If working on branches, merge the reviewed changes before collecting the submission SHA. Never overwrite the other member’s latest edits with an older extracted copy.
4. Each member makes and tests their own meaningful changes in stages. For example, Hamza can validate an alternative occupation pair against SPARQL and add a test for a newly checked route. Afnan can test an unseen paraphrase, correct its entity binding if needed, and record its evidence. Both review the grades and limits and document corrections that they can explain. Commit the changes from the member's own account as they happen. Copying half the files to each account at the end does not show this work or replace history already missing.
5. Before submitting, use the shared repository's commit history to collect representative links for each member. Never backdate commits or attribute generated starter files to a member who did not create them. Include the AI-assistance acknowledgment. The team should inspect the results and rerun on the submission laptop.

## 2. Run and check

Use the Windows commands in the README. Run the verifier, unit tests, Streamlit and at least one live question. Open the ontology in Protégé. In GraphDB, create an explicit-only repository and import `iteration1/RDF_Knowledge_Graph/jobshield_reasoning_demo_all.ttl`. The packed materialized graph has 1,720 triples. Run Q06 and Q10. For independent inference evidence, switch the app to asserted-only and back; compare the new triples with their explicit premises. The GraphDB snapshots from Iteration 1 were taken after import of the already materialized graph.

Use the packaged demonstration MP4, or record the team presenting the same steps if preferred. Upload the recording to a team-owned provider such as an unlisted video or a viewable Drive file. Check playback and the repository from the instructor's access level. Grant the instructor repository access before the deadline if it is private.

## 3. Complete the consolidated PDF

1. Finish source and result changes. If results change, generate a new run and grade it; carry its checked assessment, scores, comparison CSV and screenshots into the report. Rerun validation.
2. Push the tested source and results. Use `git rev-parse HEAD` on the exact submitted code revision. The PDF is built **after** this commit and can be attached to a release or submitted separately. Putting a PDF inside the very commit named in its contents creates a circular hash requirement.
3. Copy `report/submission.example.json` to `report/submission.local.json`. Fill in the real repository URL, full 40-character commit SHA, accessible recording URL, both usernames, verified task descriptions and representative commit URLs.
4. From PowerShell in the repository root, run (on Linux/macOS use `.venv/bin/python`):

~~~powershell
.\.venv\Scripts\python.exe -m scripts.make_report --metadata report/submission.local.json --final --out build/AI3001_Iteration2_krr-51-jobshield_kg.pdf
~~~

5. Open the resulting PDF. Check the member details, instructor access, clickable video/repository/commit URLs and final hash. Submit **only that PDF** to Classroom. The package ZIP and MP4 are for the team and external hosting.

## 4. Live viva sequence

| Time | Action | Point to explain |
|---|---|---|
| 0:00–0:35 | Open the ontology and GraphDB graph | T-Box versus A-Box, URI namespaces, O*NET statements versus curated annotations |
| 0:35–1:15 | Run Q06 and toggle the graph layer on Q10 | Explicit / derived separation for subproperty, inverse, chain, and the strict threshold |
| 1:15–2:00 | Change transition source and target | Each intermediate task and skill, reverse traversal of requiresSkill, shortest route and ranking |
| 2:00–3:00 | Ask an unseen supported question; open the evidence and exact prompt | Dynamic binding, RDF retrieval, generated text and traceable provenance |
| 3:00–3:25 | Ask a salary question | Retrieval abstains before the model call |
| 3:25–4:15 | Open Evaluation and both response texts | Identical model and prompts apart from context, full-set grading, actual errors and limitations |
| At review | Each member opens their own representative commits | Explain one implementation choice and one correction they personally verified |
