#!/usr/bin/env python3
"""Run every published result check with the standard library."""
import argparse
import subprocess
import sys
from inputs import ROOT, PAPER, PLANS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', help='also run the specified GingerGrid executable for Table II')
    args = parser.parse_args()

    def run(script, *options):
        print(f'\n{script.name}', flush=True)
        subprocess.run([sys.executable, '-B', str(script), *map(str, options)], check=True)

    run(PAPER/'scripts'/'main_result.py')
    run(PAPER/'scripts'/'check_solver.py', *(['--binary', args.binary] if args.binary else []))
    run(PAPER/'scripts'/'check_tables.py')
    run(PAPER/'scripts'/'audit.py', '--reverse')
    run(ROOT/'tools'/'alignment.py', PLANS)
    print('Verified both geometric bounds, the exact-cover enumeration and all 40 farm cases.')


if __name__ == '__main__':
    main()
