import unittest
from jobshield.graph import KnowledgeGraph
from jobshield.retrieval import fetch
from evaluation.gold import cases

class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph=KnowledgeGraph()

    def test_bound_benchmark(self):
        for case in cases():
            with self.subTest(case=case["cq"]):
                result=fetch(self.graph,case["question"])
                self.assertFalse(result.reason)
                self.assertTrue(all(row["triples"] for row in result.rows))

    def test_partial_and_unknown_requests(self):
        for question in ["Which skills are missing for Astronauts compared with Technical Writers?",
                         "What is the exposure of astronauts?", "What salary do Technical Writers earn?",
                         "Which occupations have under 65% overlap?", "What is the capital of France?"]:
            with self.subTest(question=question):
                self.assertTrue(fetch(self.graph,question).reason)

    def test_other_role_bindings(self):
        a=fetch(self.graph,"What skills do Technical Writers require?")
        b=fetch(self.graph,"What skills do Software Developers require?")
        self.assertTrue(a.rows and b.rows)
        self.assertNotEqual([r["fact"] for r in a.rows],[r["fact"] for r in b.rows])

    def test_new_route_and_exposure_questions(self):
        e=fetch(self.graph,"Can Data Entry Keyers reach Technical Writers?")
        self.assertIn("No directed route",e.rows[0]["fact"])
        e=fetch(self.graph,"Why are Data Entry Keyers highly exposed?")
        self.assertEqual(len(e.rows),6)
        self.assertIn("4 of 5",e.rows[0]["fact"])

    def test_resources_in_a_role_name_is_not_a_source_lookup(self):
        result=fetch(self.graph,"List the skills required by Human Resources Specialists.")
        self.assertFalse(result.reason)
        self.assertEqual(result.intent,"skills")
        self.assertTrue(result.rows)
        self.assertIn("Regulatory Knowledge",[row["fact"] for row in result.rows])

    def test_gap_direction(self):
        forward=fetch(self.graph,"What skills are missing from Data Entry Keyers for Business Intelligence Analysts?")
        natural=fetch(self.graph,"Which skills are required by Business Intelligence Analysts but not by Data Entry Keyers?")
        self.assertEqual(forward.rows[0]["fact"],natural.rows[0]["fact"])

    def test_unreachable_and_provenance(self):
        r=fetch(self.graph,"What is the shortest route from Technical Writers to Data Entry Keyers?")
        self.assertIn("No directed route",r.rows[0]["fact"])
        r=fetch(self.graph,"What source supports task 2 for Technical Writers?")
        self.assertIn("onetonline.org",r.rows[0]["fact"])



class CitationTests(unittest.TestCase):
    def test_partial_and_invalid_citations_are_reported(self):
        from jobshield.graph import Evidence
        from jobshield.llm import citation_audit
        evidence = Evidence("test", rows=[{"id":"E1"},{"id":"E2"}])
        audit = citation_audit("One supported item [E1]. An unresolved ID [E99].",evidence)
        self.assertEqual(audit["valid_ids"],["E1"])
        self.assertEqual(audit["invalid_ids"],["E99"])
        self.assertEqual(audit["missing_ids"],["E2"])

    def test_explicit_record_label_is_resolvable(self):
        from jobshield.graph import Evidence
        from jobshield.llm import citation_audit
        evidence=Evidence("test",rows=[{"id":"E1"},{"id":"E2"}])
        audit=citation_audit("- E1: A supported task.\nA casual E2 mention is not a citation.",evidence)
        self.assertEqual(audit["valid_ids"],["E1"])
        self.assertEqual(audit["missing_ids"],["E2"])

    def test_citation_does_not_hide_an_omitted_source_url(self):
        from jobshield.graph import Evidence
        from jobshield.llm import citation_audit
        url="https://www.onetonline.org/link/details/27-3042.00"
        evidence=Evidence("source",rows=[{"id":"E1","sources":[url]}])
        self.assertEqual(citation_audit("[E1] Task text only.",evidence)["missing_source_urls"],[url])

    def test_all_records_cited_without_modifying_model_text(self):
        from jobshield.graph import Evidence
        from jobshield.llm import citation_audit
        evidence = Evidence("test",rows=[{"id":"E1"},{"id":"E2"}])
        text = "First item [E1]. Second item [E2]."
        self.assertEqual(citation_audit(text,evidence)["missing_ids"],[])
        self.assertEqual(text,"First item [E1]. Second item [E2].")

if __name__=="__main__": unittest.main()
