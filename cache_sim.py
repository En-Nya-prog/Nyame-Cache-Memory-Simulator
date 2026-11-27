#!/usr/bin/env python3
"""Command-line cache simulator.  Use --gui to open the graphical interface."""
import argparse, sys
from cache_core import Cache, parse_trace


def main():
    p = argparse.ArgumentParser(description="Configurable cache simulator")
    p.add_argument("trace", nargs="?", help="text file, one hex address per line")
    p.add_argument("--cache-size", type=int, default=64, help="bytes (power of 2)")
    p.add_argument("--block-size", type=int, default=4, help="bytes (power of 2)")
    p.add_argument("--ways", type=int, nargs="+", default=[1, 2, 4], help="one or more way counts")
    p.add_argument("--verbose", action="store_true", help="print every access")
    p.add_argument("--gui", action="store_true", help="open the graphical interface")
    a = p.parse_args()
    if a.gui:
        import cache_gui; return cache_gui.main(a.trace)
    if not a.trace:
        p.error("trace file required (or use --gui)")
    with open(a.trace) as f:
        addrs, errs = parse_trace(f)
    for ln, txt, why in errs:
        print(f"line {ln}: '{txt}' {why}", file=sys.stderr)
    if errs: sys.exit(1)
    print(f"{'Configuration':<26}{'Accesses':>9}{'Hits':>7}{'Misses':>8}{'Hit rate':>10}")
    for w in a.ways:
        try: c = Cache(a.cache_size, a.block_size, w)
        except ValueError as e: sys.exit(f"error: {e}")
        for r in c.run(addrs):
            if a.verbose:
                print(f"  {r.address:#06x} tag={r.tag:#x} idx={r.index} off={r.offset} {'HIT' if r.hit else 'MISS'}")
        print(f"{c.kind:<26}{c.total:>9}{c.hits:>7}{c.misses:>8}{c.hit_rate:>9.2f}%")

if __name__ == "__main__":
    main()
