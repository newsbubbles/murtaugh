"""murtaugh.py — UV unwrap orchestrator + agent-facing CLI.

Ties the deterministic engines (xatlas, bpy) to the metric layer (validate_uv) so an
agent (or you) can: analyze a mesh, unwrap with a chosen engine, validate, render a
checker, or `auto` — try several strategies and pick the best by the metric score.

  python murtaugh.py analyze  <mesh>
  python murtaugh.py unwrap   <mesh> <out.glb> --engine xatlas|smart|slim|abf|conformal
  python murtaugh.py validate <mesh>
  python murtaugh.py render   <mesh> <out_dir>
  python murtaugh.py auto     <mesh> <out.glb>     # try strategies, score, pick winner

No GPU. xatlas + validate are local Python; bpy methods run via the headless Blender runner.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_uv  # noqa: E402
import blender_runner  # noqa: E402
from engines import xatlas_unwrap  # noqa: E402

BPY_UNWRAP = HERE / "bpy_scripts" / "unwrap_bpy.py"
BPY_RENDER = HERE / "bpy_scripts" / "render_check.py"


def analyze(path):
    m = trimesh.load(path, force="mesh")
    try:
        ang = m.face_adjacency_angles
        hard = float((ang > 0.5).mean())  # fraction of "sharp" (>~28deg) edges
    except Exception:
        hard = 0.0
    return {"ok": True, "file": path, "vertices": int(len(m.vertices)), "faces": int(len(m.faces)),
            "watertight": bool(m.is_watertight), "has_uvs": getattr(m.visual, "uv", None) is not None,
            "hard_surface_score": round(hard, 3),
            "kind": "hard_surface" if hard > 0.35 else "organic",
            "dimensions": [round(float(x), 4) for x in m.extents]}


def unwrap(path, out, engine, margin=0.003, sharp_deg=40, decimate=None):
    if engine == "xatlas":
        return xatlas_unwrap.unwrap(path, out, decimate)
    return blender_runner.run_script(str(BPY_UNWRAP),
                                     {"file": path, "output": out, "method": engine,
                                      "margin": margin, "sharp_deg": sharp_deg})


def score(metrics):
    """Lower = better. inf if it fails the bakeable gate (non-negotiable)."""
    if not metrics.get("ok") or not metrics["gates"]["bakeable"]:
        return float("inf")
    d, l = metrics["distortion"], metrics["layout"]
    return (max(d["symmetric_dirichlet"] - 4.0, 0.0) * 1.0      # isometric-ness
            + (1.0 - l["packing_efficiency"]) * 1.0             # wasted UV space
            + (l["island_count"] / 1000.0) * 0.5)              # seam/fragmentation penalty


def auto(path, out):
    """Try candidate strategies, validate each, pick the best bakeable one by score."""
    out_dir = os.path.dirname(os.path.abspath(out)) or "."
    os.makedirs(out_dir, exist_ok=True)
    candidates = [("xatlas", {}), ("smart", {}), ("slim", {"sharp_deg": 60})]
    ranking = []
    for engine, p in candidates:
        tmp = os.path.join(out_dir, f"_cand_{engine}.glb")
        u = unwrap(path, tmp, engine, **p)
        if not u.get("ok"):
            ranking.append({"engine": engine, "error": u.get("error", "unwrap failed")})
            continue
        m = validate_uv.validate(tmp)
        ranking.append({"engine": engine, "params": p, "score": round(score(m), 4),
                        "bakeable": m["gates"]["bakeable"], "metrics": m, "_file": tmp})
    ok = [r for r in ranking if "score" in r and r["score"] != float("inf")]
    ok.sort(key=lambda r: r["score"])
    if not ok:
        return {"ok": False, "error": "no candidate produced a bakeable UV", "ranking": ranking}
    best = ok[0]
    shutil.copyfile(best["_file"], out)
    summary = [{"engine": r["engine"], "score": r.get("score"), "bakeable": r.get("bakeable"),
                "islands": r.get("metrics", {}).get("layout", {}).get("island_count"),
                "symDir": r.get("metrics", {}).get("distortion", {}).get("symmetric_dirichlet"),
                "packing": r.get("metrics", {}).get("layout", {}).get("packing_efficiency")} for r in ranking]
    return {"ok": True, "winner": best["engine"], "output": out, "ranking": summary}


def render(path, out_dir):
    return blender_runner.run_script(str(BPY_RENDER), {"file": path, "out_dir": out_dir})


def main():
    ap = argparse.ArgumentParser(prog="murtaugh")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("analyze"); p.add_argument("mesh")
    p = sub.add_parser("unwrap"); p.add_argument("mesh"); p.add_argument("out")
    p.add_argument("--engine", default="xatlas"); p.add_argument("--margin", type=float, default=0.003)
    p.add_argument("--sharp_deg", type=float, default=40); p.add_argument("--decimate", type=int, default=None)
    p = sub.add_parser("validate"); p.add_argument("mesh"); p.add_argument("--raster", type=int, default=512)
    p = sub.add_parser("render"); p.add_argument("mesh"); p.add_argument("out_dir")
    p = sub.add_parser("auto"); p.add_argument("mesh"); p.add_argument("out")
    a = ap.parse_args()

    if a.cmd == "analyze":
        r = analyze(a.mesh)
    elif a.cmd == "unwrap":
        r = unwrap(a.mesh, a.out, a.engine, a.margin, a.sharp_deg, a.decimate)
    elif a.cmd == "validate":
        r = validate_uv.validate(a.mesh, a.raster)
    elif a.cmd == "render":
        r = render(a.mesh, a.out_dir)
    elif a.cmd == "auto":
        r = auto(a.mesh, a.out)
    print(json.dumps(r, indent=2))


if __name__ == "__main__":
    main()
