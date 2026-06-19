"""xatlas_unwrap.py — Murtaugh's primary deterministic unwrap engine.

Runs xatlas (MIT): auto chart segmentation (seams) + parameterization + atlas packing,
in one call. CPU, no deps, no Blender. Writes a new mesh with fresh UVs.

xatlas duplicates vertices at seams, so it returns a vertex remap.

Usage: python xatlas_unwrap.py <in.glb|obj> <out.glb> [--decimate 100000]
"""
import argparse
import json
import sys

import numpy as np
import trimesh
import xatlas


def unwrap(in_path, out_path, decimate=None):
    m = trimesh.load(in_path, force="mesh")
    v = np.asarray(m.vertices, dtype=np.float32)
    f = np.asarray(m.faces, dtype=np.uint32)

    # xatlas can choke on very high-poly AI meshes; decimate first if huge
    if decimate and len(f) > decimate:
        m2 = m.simplify_quadric_decimation(face_count=decimate)
        v = np.asarray(m2.vertices, dtype=np.float32)
        f = np.asarray(m2.faces, dtype=np.uint32)

    atlas = xatlas.Atlas()
    atlas.add_mesh(v, f)
    atlas.generate()                       # default chart + pack options
    vmapping, indices, uvs = atlas[0]      # new->old vert map, new faces, new uvs

    out = trimesh.Trimesh(vertices=v[vmapping], faces=indices, process=False)
    out.visual = trimesh.visual.TextureVisuals(uv=np.asarray(uvs, dtype=np.float64))
    out.export(out_path)

    u = atlas.utilization
    u = float(u[0]) if hasattr(u, "__len__") else float(u)
    return {"ok": True, "input": in_path, "output": out_path,
            "in_faces": int(len(m.faces)), "out_faces": int(len(indices)),
            "out_verts": int(len(vmapping)),
            "charts": int(atlas.chart_count), "utilization": round(u, 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--decimate", type=int, default=None)
    a = ap.parse_args()
    print(json.dumps(unwrap(a.input, a.output, a.decimate), indent=2))


if __name__ == "__main__":
    main()
