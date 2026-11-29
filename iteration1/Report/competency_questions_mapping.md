# JobShield KG - 15 Competency Questions and CQ-to-KG Mapping

Scope: Iteration 1 uses a sample of 11 occupations, not the full proposed 30-60. All exposure calculations are project-curated capability overlap for sampled core tasks, not a measured probability of automation.

| CQ | Category | Question | Model / query mapping |
|---|---|---|---|
| 01 | Multi-hop / LLM difficult | What task-specific skills explain the transition from Data Entry Keyers to a Business Intelligence Analyst (Data Analyst proxy)? | `Occupation -> hasTask -> Task -> taskNeedsSkill -> Skill -> requiresSkill^-1 -> Occupation`; CQ 05, CQ 06 |
| 02 | Inference | Which occupations are HighExposure when more than 60% of sampled core tasks have a curated AI-overlap category? | `Occupation -> hasCoreTask -> Task -> hasCapability -> AICapability.aiOverlap; threshold rule`; CQ 04, CQ 10 |
| 03 | Aggregation / filtering | What is the mean sampled-core-task exposure by occupation family, and which three roles per family have the lowest shares? | `Occupation -> inFamily -> Family; COUNT/SUM/AVG; rank ascending`; CQ 07, three_least_exposed_per_family.csv |
| 04 | Multi-hop | Which other occupations require skills associated with Data Entry Keyers tasks? | `Occupation -> hasTask -> Task -> taskNeedsSkill -> Skill <- requiresSkill <- Occupation`; CQ 06 |
| 05 | Multi-hop | Which occupations can be reached by one or more related-occupation links starting at Data Entry Keyers? | `Occupation -> relatedOccupation+ -> Occupation`; CQ 08 |
| 06 | Multi-hop | For a role, which core tasks involve data-processing capabilities and which skills support those tasks? | `Occupation -> hasCoreTask -> Task -> hasCapability; Task -> taskNeedsSkill`; CQ 02 and CQ 06 |
| 07 | Inference | Which occupation-to-task membership links are inferred from hasCoreTask subproperty semantics? | `hasCoreTask rdfs:subPropertyOf hasTask`; CQ 12 |
| 08 | Inference | Which task-to-occupation links emerge from the inverse relationship? | `hasTask owl:inverseOf taskOfOccupation`; CQ 09 |
| 09 | Inference / multi-hop | Which occupation skills can be inferred by chaining occupation tasks with task-skill links? | `hasTask o taskNeedsSkill -> hasTaskSkill`; CQ 11 |
| 10 | Aggregation / filtering | What are the overlapping and total sampled core tasks for each role, ranked by overlap share? | `Occupation -> hasCoreTask -> Task -> hasCapability -> AICapability; COUNT, SUM, ORDER BY`; CQ 04 |
| 11 | LLM difficult / provenance | Which exact source URL supports the displayed occupational task, and is its AI annotation original or curated? | `Task -> evidencedBy -> EvidenceSource; Task -> hasAssessment -> ExposureAssessment`; Source URLs in Dataset; additional SPARQL |
| 12 | Filtering | Which skills are required by Business Intelligence Analysts but not by Data Entry Keyers? | `Occupation -> requiresSkill -> Skill; FILTER NOT EXISTS`; CQ 05 |
| 13 | Multi-hop | Which occupations depend on tasks requiring skills grouped under analytical or technical skill categories? | `Occupation -> hasTask -> Task -> taskNeedsSkill -> Skill -> hasSkillCategory -> SkillCategory`; CQ 06 plus category traversal |
| 14 | LLM difficult | Exactly which occupations have an 80% overlap under the current finite curated core-task sample? | `Occupation -> hasCoreTask -> hasCapability; aggregation and equality filter`; CQ 04 |
| 15 | Multi-hop / skill hierarchy | What is the parent class of each essential, transferable or technical skill type? | `EssentialSkill/TechnicalSkill/TransferableSkill rdfs:subClassOf+ Skill`; Ontology; SPARQL property path |
