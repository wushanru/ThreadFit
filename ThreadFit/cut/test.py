#!/usr/bin/env python3
"""Run from the extracted package. Uses a local Node.js with WebAssembly."""
import argparse, subprocess
from pathlib import Path
root=Path(__file__).resolve().parent
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--extended",action="store_true")
    args=ap.parse_args()
    tests=["verify.mjs","resistance.mjs","rest.mjs","table.mjs","demo.mjs"]
    if args.extended:
        tests+=["continuous.mjs","diagonal.mjs","sweeps.mjs","pull.cjs"]
    for case in tests:
        subprocess.run(["node",case,"Cut.wasm"],cwd=root,check=True)
