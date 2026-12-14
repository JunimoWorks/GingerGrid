#!/usr/bin/env python3
"""Recompute Table II and the solver examples from GingerGrid plan files.

With --binary, also replay the two placements and check the search logs.
Uses the Python standard library and the parent project's verification code.
"""
import argparse
from collections import Counter
from pathlib import Path
import re
import subprocess
import tempfile

from audit import MAPS, PAPER, PLANS, candidates, load, map_layers, require
from check import prices, verify


OBJECTIVES = {
    "watered_crops": "B", "negative_count": "-m",
    "negative_cost": "-K", "negative_waste": "-L",
}


def table():
    body = (PAPER / "tables" / "trace.tex").read_text(encoding="utf-8")
    rows = []
    for line in body.split(r"\midrule", 1)[1].split(r"\bottomrule", 1)[0].splitlines():
        if "&" in line:
            _, obj, opt, method, live, must = (x.strip().strip("$") for x in
                                               line.split(r"\\")[0].split("&"))
            rows.append((obj, int(opt), method, int(live), int(must)))
    return rows


def trace(doc, options):
    """Apply one dual inequality at a time to the no-soil packing model."""
    costs = dict(zip((4, 8, 24, 48), doc["rules"]["costs"]))
    use_cost = doc["rules"]["min_cost"]
    live = {option for option, _, _ in options}
    mandatory = set()
    rows = []
    for j, stage in enumerate(doc["optimality"]["stages"]):
        dual = stage["dual"]
        gap = dual["upper_numerator"] - dual["scale"] * stage["value"]
        weights = prices(dual["cell_prices"])
        multipliers = dual["lock_prices"] + [-dual["scale"]]
        require(len(multipliers) == j + 1 and gap >= 0, "invalid stage data")
        mandatory.update(q for q, u in weights.items() if u > gap)
        for option, footprint, gain in options:
            cap = option[2]
            scores = [gain] + ([-costs[cap]] if use_cost else []) + [-1, gain-cap]
            slack = sum(weights.get(q, 0) for q in footprint)
            slack += sum(x*y for x, y in zip(scores, multipliers))
            require(slack >= 0, "negative dual slack")
            if j == 0 and option in ((72, 42, 48), (72, 43, 48)):
                expected = {42: (15, 7), 43: (19, 1529013)}[option[1]]
                require((gain, slack) == expected and gap == 140, "candidate example")
            if slack > gap:
                live.discard(option)
        method = {"integral_LP": "LP", "MIP": "MIP"}[stage["method"]]
        rows.append((OBJECTIVES[stage["objective"]], stage["value"],
                     method, len(live), len(mandatory)))
    return rows


def check_experiments():
    plans = [load(p) for p in sorted(PLANS.glob("*.json")) if p.name != "gap.json"]
    stages = [p["optimality"]["stages"] for p in plans]
    records = [s for group in stages for s in group]
    require((len(plans), len(records)) == (40, 146), "experiment set")
    require(Counter(s["method"] for s in records) == {"integral_LP": 99, "MIP": 47},
            "solver totals")
    equal = sum(s["method"] == "MIP" and abs(s["lp_upper_bound"]-s["value"]) < 1e-6
                for s in records)
    direct = sum(all(s["method"] == "integral_LP" for s in group) for group in stages)
    require((equal, direct) == (8, 23), "objective gaps or LP-only instances")
    doc = load(PLANS / "main-yield-soil5.json")
    verify(doc, strict=True)
    steps = doc["optimality"]["stages"]
    require([s["value"] for s in steps] == [764, -38, -28, -1117], "crop-first stages")
    require(abs(steps[0]["lp_upper_bound"] - 764 - 1/3) < 1e-6 and
            abs(steps[1]["lp_upper_bound"] + 31) < 1e-6, "crop-first bounds")
    require(doc["summary"]["waste"] == 353 and
            doc["optimality"]["alignment"]["histogram"] == [[26, 2], [27, 2]],
            "crop-first ties")
    print("40 instances, 146 stages, 99 integral LP solutions, 47 MIP calls.")
    print("23 LP-only instances. Eight MIP scores match LP bounds within 1e-6.")


def replay(binary, reference, final_row):
    args = ["--pressure", "--verbose"]
    cost = reference["rules"]["min_cost"]
    if cost:
        args.append("--min-cost")
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "layout.json"
        log = subprocess.run([str(binary.resolve()), str(MAPS / "main.json"),
                              str(output), *args], check=True, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace").stdout
        actual = load(output)
    verify(actual, strict=True)
    require(actual["summary"] == reference["summary"], "replay scores")
    hits = re.search(r"Alignment: (\d+) candidates, (\d+) mandatory cells", log)
    stats = re.search(r"Alignment: (\d+) nodes, (\d+) feasible, (\d+) best at (\d+)", log)
    require(hits and stats, "missing --verbose search statistics")
    size = tuple(map(int, hits.groups()))
    search = tuple(map(int, stats.groups()))
    print(" ".join(args), "candidates/tiles", size, "nodes/layouts/ties/score", search)
    if size != final_row[3:] or search != ((40, 4, 2, 26) if cost else (47, 3, 1, 47)):
        raise ValueError("Search trace differs from the paper. Compare the LP duals "
                         "and solver build before interpreting the search counts.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="path to the GingerGrid executable")
    args = parser.parse_args()
    field, sites = map_layers(load(MAPS / "main.json"))
    options = list(candidates(field, sites, 4))
    tiles = set().union(*(f for _, f, _ in options))
    require((len(sites), 4*len(sites)-len(options)) == (1080, 484), "initial choices")
    require((len(tiles), len(options), sum(len(f) for _, f, _ in options)) ==
            (1649, 3836, 90216), "packing matrix")
    rows = []
    for case in ("main-pressure", "main-pressure-cost"):
        doc = load(PLANS / (case + ".json"))
        verify(doc, strict=True)
        observed = trace(doc, options)
        print(case, *observed, sep="\n  ")
        rows.extend(observed)
        if doc["rules"]["min_cost"]:
            cost = doc["optimality"]["stages"][1]
            require(abs(cost["lp_upper_bound"] + 171) < 1e-6, "fractional LP example")
        else:
            require(doc["optimality"]["alignment"]["histogram"] ==
                    [[44, 1], [46, 1], [47, 1]], "alignment example")
        if args.binary:
            replay(args.binary, doc, observed[-1])
    require(rows == table(), "Table II differs from recorded duals or scores")
    check_experiments()


if __name__ == "__main__":
    main()
