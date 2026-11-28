# Inference audit - JobShield KG

All examples below are inferred under the stated schema or project rule. They do **not** occur in the asserted instance graph.
The `jobshield_derived_facts.ttl` file materializes results for reproducible SPARQL runs without relying on GraphDB inference settings. The OWL/RDFS schema examples can also be demonstrated using a suitable GraphDB reasoner.

## Example 1 - RDFS subproperty
- Explicit: Data Entry Keyers `js:hasCoreTask` Task 43-9021.00/01.
- Schema: `js:hasCoreTask rdfs:subPropertyOf js:hasTask`.
- Inferred: Data Entry Keyers `js:hasTask` Task 43-9021.00/01.

## Example 2 - OWL inverse
- Explicit: Data Entry Keyers `js:hasTask` Task 43-9021.00/06.
- Schema: `js:hasTask owl:inverseOf js:taskOfOccupation`.
- Inferred: Task 43-9021.00/06 `js:taskOfOccupation` Data Entry Keyers.

## Example 3 - OWL property chain
- Explicit: Data Entry Keyers `js:hasCoreTask` Task 43-9021.00/01; that task `js:taskNeedsSkill` Data Accuracy.
- Schema: `hasCoreTask subPropertyOf hasTask` and `hasTask o taskNeedsSkill -> hasTaskSkill`.
- Inferred: Data Entry Keyers `js:hasTaskSkill` Data Accuracy.

## Example 4 - Custom project threshold rule
- Explicit: 5 sampled tasks marked core for Data Entry Keyers; 4 link to capability categories marked `aiOverlap=true`.
- Rule: `4 / 5 = 0.80 > 0.60` under the **project heuristic**, so label the occupation HighExposureOccupation.
- Inferred: Data Entry Keyers `rdf:type js:HighExposureOccupation`.
- Limitation: 0.80 is NOT a measured job-loss probability, and this is NOT an O*NET or Anthropic official exposure label.

## Validation

- Asserted instance graph: 1190 triples. Ontology: 186 triples. Derived file: 344 new triples.
- Derived examples are checked in `Scripts/test_project.py` to ensure they are absent from asserted data.
