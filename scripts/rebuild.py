"""Recreate the original graph with the recovered scripts inside an isolated directory."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from rdflib import Graph
from rdflib.compare import isomorphic
from jobshield.graph import BASE, ROOT

def main():
    with tempfile.TemporaryDirectory(prefix="jobshield-rebuild-") as work:
        path=Path(work)
        shutil.copytree(ROOT/"legacy/Scripts",path/"Scripts")
        (path/"SPARQL_Queries").mkdir()
        for script in ("build_graph.py","run_queries.py"):
            subprocess.run([sys.executable,str(path/"Scripts"/script)],cwd=path,check=True)
        for f in [*sorted((BASE/"RDF_Knowledge_Graph").glob("*.ttl")), BASE/"Ontology/jobshield_ontology.ttl"]:
            restored=path/f.relative_to(BASE)
            if not isomorphic(Graph().parse(restored),Graph().parse(f)):
                raise ValueError("Rebuilt graph differs: "+f.name)
        print("All five regenerated Turtle graphs match the frozen graph up to blank-node renaming.")
        print("Use scripts.verify for the final archive's corrected SPARQL 01 and all canonical query outputs.")

if __name__=="__main__":
    main()
