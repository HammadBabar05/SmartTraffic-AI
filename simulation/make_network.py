"""
Network generator.

Builds an N x N grid with 200 m between intersections, 200 m external entry and
exit roads and 2 lanes per road. Traffic signals are placed ONLY at the inner
intersections (A0, A1, ... for N = 2; A0 ... C2 for N = 3). The boundary nodes
are plain priority junctions without a signal.

Usage (from repo root):
    python simulation/make_network.py --grid 2   -> simulation/network/grid.net.xml
    python simulation/make_network.py --grid 3   -> simulation/network/grid3.net.xml

After generation the network is checked with sumolib: the set of traffic
lights must equal the set of inner intersections and every road must have
2 lanes.
"""

import argparse
import os
import subprocess
import sys

import sumolib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NETWORK_DIR = os.path.join(ROOT, "simulation", "network")


def inner_ids(n):
    """Node ids of the inner intersections: A0, A1, ..., B0, ... (letter = column)."""
    return [f"{chr(ord('A') + i)}{j}" for i in range(n) for j in range(n)]


def output_path(n):
    name = "grid.net.xml" if n == 2 else f"grid{n}.net.xml"
    return os.path.join(NETWORK_DIR, name)


def generate(n, out):
    ids = inner_ids(n)
    cmd = [
        "netgenerate",
        "--grid",
        f"--grid.number={n}",
        "--grid.length=200",
        "--grid.attach-length=200",
        "--default.lanenumber=2",
        "--default-junction-type=priority",
        f"--tls.set={','.join(ids)}",
        "-o", out,
    ]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(cmd, check=True)
    return ids


def verify(out, expected_ids):
    net = sumolib.net.readNet(out)
    found = sorted(t.getID() for t in net.getTrafficLights())
    expected = sorted(expected_ids)
    lanes = sorted({e.getLaneNumber() for e in net.getEdges()})

    ok = True
    print(f"Traffic lights found   : {found}")
    print(f"Traffic lights expected: {expected}")
    if found != expected:
        ok = False
        print("ERROR: traffic light set does not match the inner intersections")
    print(f"Lanes per road         : {lanes}")
    if lanes != [2]:
        ok = False
        print("ERROR: every road must have exactly 2 lanes")
    print(f"Roads                  : {len(net.getEdges())}")
    return ok


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--grid", type=int, default=2, choices=[2, 3])
    args = p.parse_args()

    out = output_path(args.grid)
    ids = generate(args.grid, out)
    print(f"\nWritten: {out}")
    if not verify(out, ids):
        sys.exit(1)
    print("Network OK.")


if __name__ == "__main__":
    main()