"""Use live experiment files in a source tree, or the snapshot in the paper ZIP."""
from pathlib import Path
import sys

PAPER = Path(__file__).resolve().parents[1]
parent = PAPER.parent
if all((parent / item).exists() for item in
       ('tools/check.py', 'data/main.json', 'results/plans/main-pressure.json')):
    ROOT = parent
else:
    ROOT = PAPER / 'supplement'
if not (ROOT/'tools'/'check.py').is_file():
    raise FileNotFoundError('Extract the full paper ZIP or place paper/ in the GingerGrid project.')
sys.path.insert(0, str(ROOT/'tools'))
MAPS = ROOT/'data'
BASE = ROOT/'results'/'verification'
PLANS = ROOT/'results'/'plans'
