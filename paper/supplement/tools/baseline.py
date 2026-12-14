"""Reconstruct the pre-alignment layouts used by the paper, reusing current proofs."""
from pathlib import Path
from functools import lru_cache
from check import load

@lru_cache(maxsize=1)
def snapshots():
    path=Path(__file__).resolve().parents[1]/"results"/"verification"/"before-alignment.json"
    return load(path)["plans"]

def paper_plan(path):
    doc=load(path)
    if "alignment" not in doc["optimality"]:
        return doc
    previous=snapshots()[Path(path).stem]
    doc["objective_order"].remove("max_aligned_pairs")
    doc["optimality"].pop("alignment")
    first,*others=previous["cases"]
    doc.update(first,alternatives=others,enumeration=dict(complete=previous["complete"],saved=1+len(others)))
    return doc
