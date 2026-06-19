# First results (2026-06-19): metric layer + xatlas baseline work

Built `validate_uv.py` (the moat) and `engines/xatlas_unwrap.py`, tested on the datastorm
Guard mesh (37,684 tris) which carries the original Rodin-generated UVs. Pure system Python
(trimesh + numpy + xatlas), no Blender, no GPU.

## Before/after on the Guard
| | flips | overlap | bakeable | symDirichlet (4.0=isometric) | stretch L2 / L∞ | conformal mean/max | area CV | packing | islands |
|---|---|---|---|---|---|---|---|---|---|
| **Rodin original** | 3 | 3e-5 | NO | 4.68 | 1.04 / 4.08 | 1.46 / 27.8 | 0.28 | 0.67 | 44 |
| **xatlas (Murtaugh)** | 0 | 1e-5 | YES | 4.03 | 1.00 / 2.59 | 1.03 / 15.5 | 0.11 | 0.57 | 733 |

## Reading
- **The metric layer caught a real defect vision can't**: the generated mesh's own UVs *fail the
  bakeable gate* (3 folded triangles). Objective, structured, no screenshots.
- **xatlas baseline is objectively better**: passes the gate (0 folds, no overlap) AND lower
  distortion across the board (symDirichlet 4.03 vs 4.68, near-isometric; conformal ~1.03; area
  CV 0.11 = far more uniform texel density).
- **The tradeoff is visible and quantified**: xatlas has many more islands (733 vs 44) and slightly
  worse packing (0.57 vs 0.67). Classic UV multi-objective: more charts -> lower distortion but more
  seams + worse packing. This is exactly the signal the LLM orchestrates around.

## Implementation notes / gotchas
- Distortion from per-triangle 2x2 Jacobian (3D-in-plane -> UV), SVD -> singular values. Global UV
  scale normalized so total UV area == total 3D area, so symmetric Dirichlet is scale-meaningful
  (4.0 == perfect isometric).
- Fold detection must be PER-ISLAND (each xatlas chart is oriented independently; a global winding
  test wrongly flagged ~half the tris). A fold = a triangle disagreeing with its own chart's majority.
- Minor: validate's island count (733) > xatlas-reported charts (463) — glb round-trip through trimesh
  changes vertex welding. Soft metric; revisit if it matters.

## Engine bake-off (all on the Guard, scored by validate_uv)
| engine | bakeable | flips | symDir | L2 | Linf | areaCV | packing | islands |
|---|---|---|---|---|---|---|---|---|
| Rodin original | NO | 3 | 4.68 | 1.04 | 4.08 | 0.28 | 0.67 | 44 |
| **xatlas** | YES | 0 | 4.03 | 1.00 | 2.59 | 0.11 | **0.57** | **733** |
| bpy-smart | YES | 0 | 4.11 | ~1 | **1.08** | 0.12 | 0.25 | 1449 |
| bpy-slim | YES | 0 | 4.05 | ~1 | 2.66 | **0.10** | 0.26 | 2722 |

- **xatlas is the default.** All Murtaugh engines pass the gate + hit near-isometric distortion, but
  xatlas wins layout (best packing, fewest auto-islands). bpy-smart has the best worst-case stretch
  (L∞ 1.08) but at a catastrophic island/packing cost.
- **Key insight: seam strategy dominates packing.** My bpy seaming (sharp edges @40deg) over-fragments
  a bumpy AI mesh into 1.4k-2.7k tiny islands -> tanks packing. xatlas's internal chart segmentation is
  far smarter. So the bpy tier's weakness is SEAMING, not flattening (flattening is near-perfect). This
  is exactly the dial the LLM orchestration tunes, guided by these metrics.

## Next
- LLM orchestration / seam strategy: tune seam params (sharpness, smart angle limit) to balance
  distortion vs island-count/packing; or feed xatlas chart options. The metric vector is the reward.
- Possibly: post-process to MERGE over-fragmented islands, or raise the sharp-edge threshold a lot.
- LLM orchestration: classify mesh -> pick engine + seam strategy -> unwrap -> read metric vector ->
  iterate to balance distortion vs island-count/packing.
- `render_check.py` checker-texture render for the final vision sanity pass.
