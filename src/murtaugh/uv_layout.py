"""uv_layout.py — render a mesh's UV map as an image (islands colored), for eyeballing.

Usage: python uv_layout.py <mesh> <out.png> [title]
"""
import sys

import numpy as np
import trimesh
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection


def render(path, out_png, title=""):
    m = trimesh.load(path, force="mesh")
    uv = np.asarray(m.visual.uv, dtype=np.float64)
    faces = np.asarray(m.faces)

    n = len(m.vertices)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for f in faces:
        r = find(f[0])
        for v in f[1:]:
            parent[find(v)] = r
    roots = np.array([find(i) for i in range(n)])
    face_isl = roots[faces[:, 0]]
    uniq = np.unique(face_isl)
    rng = np.random.default_rng(7)
    cmap = {isl: rng.uniform(0.25, 1.0, 3) for isl in uniq}

    polys = uv[faces]
    fc = np.array([cmap[i] for i in face_isl])
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.add_collection(PolyCollection(polys, facecolors=fc, edgecolors=(0, 0, 0, 0.35), linewidths=0.08))
    lo, hi = uv.min(0), uv.max(0)
    pad = 0.02 * (hi - lo + 1e-6)
    ax.set_xlim(lo[0] - pad[0], hi[0] + pad[0])
    ax.set_ylim(lo[1] - pad[1], hi[1] + pad[1])
    ax.set_aspect("equal")
    ax.invert_yaxis()
    ax.set_title(f"{title}   |   {len(uniq)} islands, {len(faces)} tris")
    ax.set_facecolor("0.12")
    plt.savefig(out_png, dpi=110, bbox_inches="tight")
    plt.close()
    print(f"wrote {out_png} ({len(uniq)} islands)")


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
