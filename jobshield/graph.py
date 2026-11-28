"""Read-only RDF layers, typed path traversal and traceable result records."""
from collections import deque
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from rdflib import Graph, Namespace, RDF, RDFS
from rdflib.namespace import DCTERMS

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "iteration1"
JS = Namespace("https://jobshield.example.org/ontology#")
RES = "https://jobshield.example.org/resource/"


class KnowledgeGraph:
    def __init__(self, base=BASE):
        files = base / "RDF_Knowledge_Graph"
        self.schema = Graph().parse(base / "Ontology/jobshield_ontology.ttl")
        self.instances = Graph().parse(files / "jobshield_instances.ttl")
        self.asserted = self.schema + self.instances
        self.derived = Graph().parse(files / "jobshield_derived_facts.ttl")
        self.all = self.asserted + self.derived
        self.roles = sorted(self.instances.subjects(RDF.type, JS.Occupation), key=self.label)

    def label(self, term):
        value = self.all.value(term, RDFS.label)
        return str(value) if value is not None else str(term).split("#")[-1]

    def objects(self, node, predicate):
        return sorted(set(self.all.objects(node, predicate)), key=lambda n: (self.label(n), str(n)))

    def required(self, role):
        return set(self.instances.objects(role, JS.requiresSkill))

    def tasks(self, role, core=False):
        return sorted(self.all.objects(role, JS.hasCoreTask if core else JS.hasTask), key=str)

    def member(self, role, task):
        pred = JS.hasCoreTask if (role, JS.hasCoreTask, task) in self.instances else JS.hasTask
        return role, pred, task

    def bridges(self, start, target=None):
        """Emit complete witnesses. The final stored requiresSkill edge is traversed backwards."""
        for task in self.tasks(start):
            for skill in self.objects(task, JS.taskNeedsSkill):
                for other in sorted(self.instances.subjects(JS.requiresSkill, skill), key=self.label):
                    if other != start and (target is None or other == target):
                        yield task, skill, other, [self.member(start, task),
                            (task, JS.taskNeedsSkill, skill), (other, JS.requiresSkill, skill)]

    def routes(self, start):
        """One shortest path per reachable other role. Resolve equal lengths by role label."""
        paths = {start: [start]}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for other in self.objects(current, JS.relatedOccupation):
                if other not in paths:
                    paths[other] = paths[current] + [other]
                    queue.append(other)
        del paths[start]
        return paths

    def exposure(self, role):
        tasks = self.tasks(role, core=True)
        proof, hits = [], 0
        for task in tasks:
            proof.append(self.member(role, task))
            flags = []
            for cap in self.objects(task, JS.hasCapability):
                proof.append((task, JS.hasCapability, cap))
                for flag in self.objects(cap, JS.aiOverlap):
                    flags.append(flag.toPython())
                    proof.append((cap, JS.aiOverlap, flag))
            if not flags:
                raise ValueError("Missing overlap evidence for " + str(task))
            hits += any(flags)
        return hits, len(tasks), proof

    def ranking(self, start):
        rows = []
        for target, path in self.routes(start).items():
            source_skills, target_skills = self.required(start), self.required(target)
            missing = sorted(map(self.label, target_skills - source_skills))
            shared = sorted(map(self.label, target_skills & source_skills))
            rows.append(dict(target=self.label(target), missing=missing, shared=shared,
                             coverage=float(Fraction(len(shared), len(target_skills))) if target_skills else 0,
                             hops=len(path)-1, path=list(map(self.label, path))))
        return sorted(rows, key=lambda r: (len(r["missing"]), -r["coverage"], r["hops"], r["target"]))

    def source_links(self, triples):
        urls = set()
        for s, _, o in triples:
            for n in (s, o):
                for ref in self.instances.objects(n, JS.evidencedBy):
                    urls.update(map(str, self.instances.objects(ref, DCTERMS.identifier)))
                urls.update(map(str, self.instances.objects(n, DCTERMS.source)))
        return sorted(urls)

    def compact(self, term):
        value = str(term)
        prefixes = [(str(JS),"js:"), (RES,""), (str(RDF),"rdf:"), (str(RDFS),"rdfs:"),
                    ("http://www.w3.org/2002/07/owl#","owl:"), (str(DCTERMS),"dct:")]
        for uri, short in prefixes:
            if value.startswith(uri):
                return short + value[len(uri):]
        return value

    def trace(self, triple):
        if triple in self.asserted:
            layer = "explicit"
        elif triple in self.derived:
            layer = "inferred"
        else:
            raise ValueError(f"Missing witness triple {triple}")
        return dict(layer=layer, s=triple[0].n3(), p=triple[1].n3(), o=triple[2].n3(),
                    display=" ".join(self.compact(t) for t in triple))


@dataclass
class Evidence:
    intent: str
    scope: str = ""
    rows: list = field(default_factory=list)
    reason: str = ""

    def add(self, kg, fact, triples, method, note=""):
        unique = list(dict.fromkeys(triples))
        self.rows.append(dict(id=f"E{len(self.rows)+1}", fact=fact, method=method, note=note,
                              triples=[kg.trace(t) for t in unique], sources=kg.source_links(unique)))

    def prompt_context(self):
        records = [f"[{row['id']}] {row['fact']}" for row in self.rows]
        return (self.scope + f"\nThe query returned {len(self.rows)} result records.\n" +
                "\n".join(records) +
                "\nEach record is backed by the RDF triples and source links retained in the evidence trace.")
