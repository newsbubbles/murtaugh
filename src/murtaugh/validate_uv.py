"""validate_uv.py — Murtaugh's metric layer (the moat).

Loads a mesh with a UV map and computes a structured UV-quality vector + hard gates,
entirely from the per-triangle map Jacobian. No vision, no Blender — trimesh + numpy.

Metrics (see notes/01-landscape.md):
  gates (binary, must pass to be "bakeable"): flipped_triangles == 0, overlap ~ 0
  distortion: symmetric Dirichlet (area-weighted mean; 4.0 == perfect isometric),
              Sander L2 (rms) + L-inf (max) stretch, conformal sigma1/sigma2, area CV
  layout: packing efficiency, island count

Usage: python validate_uv.py <mesh.glb|obj> [--raster 512]
Emits a JSON metric vector on stdout.
"""
import argparse
import json
import sys

import numpy as np
import trimesh


def _two_by_two_inv(M):  # batched inverse of (n,2,2)
    a, b, c, d = M[:, 0, 0], M[:, 0, 1], M[:, 1, 0], M[:, 1, 1]
    det = a * d - b * c
    inv = np.empty_like(M)
    inv[:, 0, 0], inv[:, 0, 1] = d, -b
    inv[:, 1, 0], inv[:, 1, 1] = -c, a
    return inv / det[:, None, None], det


def jacobians(P3, UV):
    """Per-triangle 2x2 Jacobian of the (3D-in-plane -> UV) map. P3:(n,3,3) UV:(n,3,2)."""
    e1 = P3[:, 1] - P3[:, 0]
    e2 = P3[:, 2] - P3[:, 0]
    nrm = np.cross(e1, e2)
    area3d = 0.5 * np.linalg.norm(nrm, axis=1)
    l1 = np.linalg.norm(e1, axis=1)
    xax = e1 / np.maximum(l1, 1e-12)[:, None]
    nhat = nrm / np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)[:, None]
    yax = np.cross(nhat, xax)
    # 3D triangle in its own 2D plane: a=(0,0), b=(l1,0), c=(e2.x, e2.y)
    D = np.zeros((len(P3), 2, 2))
    D[:, 0, 0] = l1
    D[:, 0, 1] = np.einsum("ij,ij->i", e2, xax)
    D[:, 1, 1] = np.einsum("ij,ij->i", e2, yax)  # D[:,1,0] stays 0
    Duv = np.zeros((len(P3), 2, 2))
    Duv[:, :, 0] = UV[:, 1] - UV[:, 0]
    Duv[:, :, 1] = UV[:, 2] - UV[:, 0]
    Dinv, detD = _two_by_two_inv(D)
    J = Duv @ Dinv
    detDuv = Duv[:, 0, 0] * Duv[:, 1, 1] - Duv[:, 0, 1] * Duv[:, 1, 0]
    return J, area3d, detD, detDuv


def vertex_roots(faces, n_verts):
    """Union-find over faces; returns the root label per vertex (UV islands = components)."""
    parent = np.arange(n_verts)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for f in faces:
        r0 = find(f[0])
        for v in f[1:]:
            parent[find(v)] = r0
    return np.array([find(i) for i in range(n_verts)])


def raster_overlap(UV, faces_uv, res):
    """Fraction of covered texels touched by >1 triangle (gross overlap gate)."""
    uv = UV.copy()
    lo, hi = uv.min(0), uv.max(0)
    span = np.maximum(hi - lo, 1e-9)
    uv = (uv - lo) / span  # normalize to [0,1] bbox
    count = np.zeros((res, res), dtype=np.int32)
    tris = uv[faces_uv] * (res - 1)
    for t in tris:
        minx, miny = np.floor(t.min(0)).astype(int)
        maxx, maxy = np.ceil(t.max(0)).astype(int)
        minx, miny = max(minx, 0), max(miny, 0)
        maxx, maxy = min(maxx, res - 1), min(maxy, res - 1)
        if maxx < minx or maxy < miny:
            continue
        xs, ys = np.meshgrid(np.arange(minx, maxx + 1), np.arange(miny, maxy + 1))
        px = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
        a, b, c = t[0], t[1], t[2]
        v0, v1, v2 = b - a, c - a, px - a
        d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
        d20, d21 = v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-12:
            continue
        u = (d11 * d20 - d01 * d21) / den
        v = (d00 * d21 - d01 * d20) / den
        inside = (u >= 0) & (v >= 0) & (u + v <= 1)
        if inside.any():
            np.add.at(count, (ys.ravel()[inside], xs.ravel()[inside]), 1)
    covered = count >= 1
    if covered.sum() == 0:
        return 0.0, 0.0
    overlap = (count >= 2).sum() / covered.sum()
    packing = covered.sum() / count.size  # texels used within the UV bbox
    return float(overlap), float(packing)


def validate(path, res=512):
    m = trimesh.load(path, force="mesh")
    uv = getattr(m.visual, "uv", None)
    if uv is None:
        return {"ok": False, "error": "mesh has no UV map"}
    uv = np.asarray(uv, dtype=np.float64)
    faces = np.asarray(m.faces)
    P3 = m.vertices[faces]            # (n,3,3)
    UV = uv[faces]                    # (n,3,2)

    J, area3d, detD, detDuv = jacobians(P3, UV)
    uv_area = 0.5 * np.abs(detDuv)
    good = (area3d > 1e-12) & (uv_area > 1e-15)

    # global scale so total UV area == total 3D area -> symmetric Dirichlet is scale-meaningful
    s = np.sqrt(area3d[good].sum() / uv_area[good].sum())
    sv = np.linalg.svd(J[good] * s, compute_uv=False)  # (m,2) singular values desc
    s1, s2 = sv[:, 0], np.maximum(sv[:, 1], 1e-9)
    w = area3d[good] / area3d[good].sum()

    sym_dirichlet = float(np.sum(w * (s1**2 + s2**2 + 1.0 / s1**2 + 1.0 / s2**2)))
    stretch_l2 = float(np.sqrt(np.sum(w * (s1**2 + s2**2) / 2.0)))
    stretch_linf = float(s1.max())
    conformal_mean = float(np.sum(w * (s1 / s2)))
    conformal_max = float((s1 / s2).max())
    area_ratio = (s1 * s2)
    area_cv = float(np.std(area_ratio) / max(np.mean(area_ratio), 1e-9))

    # gates: a flip/fold is a triangle whose UV winding disagrees with its OWN chart's
    # majority winding (each chart may be oriented independently, so compare per-island).
    roots = vertex_roots(faces, len(m.vertices))
    face_isl = roots[faces[:, 0]]
    sgn = np.sign(detDuv)
    flips = 0
    for isl in np.unique(face_isl[good]):
        s = sgn[good & (face_isl == isl)]
        flips += int(min((s > 0).sum(), (s < 0).sum()))
    islands = int(len(np.unique(face_isl[good])))
    overlap, packing = raster_overlap(uv, faces, res)

    bakeable = flips == 0 and overlap < 0.005
    verdict = "bakeable" if bakeable else ("fails_gates" if (flips or overlap >= 0.005) else "ok")
    if bakeable and sym_dirichlet > 6.0:
        verdict = "bakeable_high_distortion"

    return {
        "ok": True, "file": path, "triangles": int(good.sum()),
        "gates": {"flipped_triangles": flips, "overlap_frac": round(overlap, 5),
                  "bakeable": bool(bakeable)},
        "distortion": {"symmetric_dirichlet": round(sym_dirichlet, 4),
                       "stretch_L2": round(stretch_l2, 4), "stretch_Linf": round(stretch_linf, 3),
                       "conformal_mean": round(conformal_mean, 4), "conformal_max": round(conformal_max, 2),
                       "area_cv": round(area_cv, 4)},
        "layout": {"packing_efficiency": round(packing, 4), "island_count": islands},
        "verdict": verdict,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mesh")
    ap.add_argument("--raster", type=int, default=512)
    a = ap.parse_args()
    print(json.dumps(validate(a.mesh, a.raster), indent=2))


if __name__ == "__main__":
    main()
