# UV unwrapping landscape (survey 2026-06-19)

Thesis check: it holds. **Lead deterministic, validate with structured metrics, treat ML as an
optional semantic seam layer gated on the same metrics.** AI mesh generators ship bad/no UVs, so
re-unwrap is mandatory — that's the wedge.

## Engines

| Engine | Type | What it does | License | Commercial | Maturity |
|---|---|---|---|---|---|
| **xatlas** / xatlas-python | det | seam(chart) + unwrap + pack, no deps; exposes `utilization` (packing %) + chart counts | MIT | ✅ clean | production (Godot/Filament); used in Hunyuan3D/ComfyUI |
| **Blender bpy** UV ops | det | Smart UV Project, Unwrap (ABF / LSCM / **SLIM**=Minimum Stretch, added 4.3), Pack Islands (real packer in 4.x), Minimize Stretch, Seams-from-Islands, built-in stretch overlay | GPL | ✅ via subprocess | production |
| **BFF** (boundary-first-flattening) | det | conformal flatten w/ boundary angle/scale control; needs a cut (no auto-seam) | MIT | ✅ | mature |
| **geometry-central** | det | BFF + intrinsic methods + halfedge ops; good for metric math too | MIT | ✅ | mature |
| **libigl** | det | LSCM/ARAP/SLIM/harmonic + Jacobians (metric building blocks); needs cuts | MPL2 | ✅ (file-level copyleft) | mature |
| **OptCuts** | det | joint cut+param to a distortion bound (automatic seams); slow | research (bundles libigl) | verify | works |
| **PartUV** (SIGGRAPH Asia 2025) | hybrid | learned semantic part decomp (PartField) → chart seg → ABF/LSCM; **targets AI-gen meshes** | code TBD; weights = PartField/**Objaverse** | ⚠️ verify weights/data | new (Dec 2025), GPU |
| **SeamCrafter / ArtUV(SeamGPT) / Nuvo** | ML | learned seam/UV | no confirmed clean weights; Objaverse lineage | ❌ for now | research |
| **Microsoft UVAtlas** | det | isochart seg+param+pack | MIT | ✅ but **archived Apr 2026, "don't use for new projects"** | EOL |

Licensing notes:
- Clean MIT (link freely): xatlas, BFF, geometry-central, (UVAtlas but EOL). libigl = MPL2 (commercial-OK).
- **Blender GPL**: don't link bpy into proprietary code; drive `blender --background --python` as a
  subprocess — legally clean and the standard way (same pattern riggs uses).
- **ML weights are the trap**: PartUV/SeamCrafter/ArtUV inherit Objaverse / Objaverse-XL training data
  (unclear/non-permissive terms). Verify-before-ship, separate from code license.

## Quality metrics (the validation layer = the moat)
Per-triangle from the map Jacobian J (singular values σ₁≥σ₂), then aggregate (area-weighted):

| Metric | Per-tri | Aggregate | Target |
|---|---|---|---|
| conformal/angle | σ₁/σ₂ | mean+max | →1 |
| authalic/area | σ₁·σ₂ (or UVarea/3Darea) | mean; variance | →1, low var |
| **stretch (Sander 2001)** | L2 = √((σ₁²+σ₂²)/2); **L∞ = σ₁** | RMS (L2), max (L∞) | minimize |
| **symmetric Dirichlet** | area·(‖J‖²_F+‖J⁻¹‖²_F) | sum/mean (∞ on flip) | minimize, finite |
| **flips/injectivity** | sign(det J) | count | **0 (hard gate)** |
| **island overlap** | raster/tri-intersect across islands | overlap area frac | **~0 (hard gate)** |
| packing efficiency | — | used/total (xatlas `utilization`) | maximize |
| texel-density uniformity | TD=(px·√3Darea)/√UVarea | stddev/CV across islands | low |
| seam length / island count | — | totals | minimize |

- **Symmetric Dirichlet** = best single scalar (blows up on stretch AND folds); what modern methods report.
- **Sander L2/L∞ stretch** = canonical isometric metric; L∞ catches local pinching. (cse.ust.hk/~psander/docs/tmpm.pdf)
- Hard gates (binary, must pass to be bakeable): **zero flips, overlap ≈ 0**.
- Compute from Python: `bpy` (per-loop UV + stretch overlay), `igl` (Jacobians/energies), `trimesh`+`numpy`
  (area ratios + raster overlap). **No turnkey UV-QA PyPI package exists** — standardizing this bundle is the value.

## Seam placement
- curvature/angle-threshold (Smart UV Project, xatlas chartoptions): fast, good hard-surface, over-fragments organics.
- D-charts / isochart (xatlas, UVAtlas): developable-proxy fitting, better charts, no semantics.
- joint cut+param (OptCuts): distortion-bounded automatic seams, slow, strong for arbitrary geometry.
- part/symmetry-aware (PartUV): seams along learned semantic parts → most artist-like; best current answer for
  noisy AI character meshes. Organic/humanoid seam placement is the genuinely hard axis; hard-surface is solved.

## AI mesh-gen UV quality
Assume you must re-unwrap. Hunyuan3D-2/TRELLIS bolt xatlas on post-gen; Tripo/Meshy/Rodin "expect
post-processing"; SF3D bakes UV-unwrap into generation (proof the field knows raw output is unusable).
This is Murtaugh's premise, confirmed.

## Recommendation
1. **xatlas (xatlas-python), MIT — primary.** seam+unwrap+pack in one call, `utilization` free, links closed-source. Pre-decimate >100k-face AI meshes (known failure mode).
2. **bpy subprocess — organic/quality tier.** SLIM unwrap + 4.x Pack Islands + stretch overlay.
3. **BFF + geometry-central, MIT — premium per-chart flatten + C++ metric math.**
4. **libigl (MPL2) — Python metric/parameterization building blocks (`igl`).**
5. **OptCuts — automatic-seam escape hatch** for pathological meshes.
6. **PartUV — optional, experimental semantic-seam engine** (gated by metrics; verify code+PartField/Objaverse terms first).
Avoid: UVAtlas (EOL), leading with any neural seam model (no clean weights).

## Key source URLs
xatlas https://github.com/jpcy/xatlas · xatlas-python https://github.com/mworchel/xatlas-python ·
Blender UV https://docs.blender.org/manual/en/latest/modeling/meshes/editing/uv.html · SLIM 4.3
https://www.cgchannel.com/2024/09/check-out-blender-4-3s-new-slim-uv-unwrapping-system/ · BFF
https://github.com/GeometryCollective/boundary-first-flattening · geometry-central
https://github.com/nmwsharp/geometry-central · libigl https://libigl.github.io/license/ · OptCuts
https://github.com/liminchen/OptCuts · Sander stretch https://www.cse.ust.hk/~psander/docs/tmpm.pdf ·
sym-Dirichlet https://arxiv.org/pdf/2509.00406 · PartUV https://github.com/EricWang12/PartUV
(https://arxiv.org/abs/2511.16659) · SeamCrafter https://arxiv.org/html/2509.20725v2 · ArtUV
https://arxiv.org/abs/2509.20710 · Nuvo https://arxiv.org/abs/2312.05283 · Hunyuan3D+xatlas
https://arxiv.org/html/2501.12202v1 · SF3D https://arxiv.org/html/2408.00653v1 · UVAtlas (EOL)
https://github.com/microsoft/UVAtlas
