# Murtaugh architecture (proposed)

Same shape as riggs: cross-platform headless Blender runner + bpy scripts, deterministic engines,
a structured metric/validation layer, and an LLM tool surface that orchestrates and verifies. Vision
only for a final sanity render.

## Pipeline
```
mesh (glb/fbx/obj)
  -> analyze        (geometry stats, organic-vs-hardsurface, symmetry, hard edges, existing UVs)
  -> seam strategy  (LLM picks method + anatomical seam hints from deterministic landmarks)
  -> unwrap         (engine: xatlas | bpy-SLIM | per-chart BFF)
  -> pack           (xatlas pack | bpy Pack Islands)
  -> validate       (structured metric vector + hard gates)   <-- the moat
  -> [iterate if gates fail / metrics poor]
  -> checker render (one vision sanity pass)
  -> textured-ready mesh
```

## Components
- `src/murtaugh/blender_runner.py` — reuse riggs' cross-platform headless Blender launcher (find
  Blender, run a bpy script with JSON args, parse a RIGGS_RESULT-style block). Lift it from riggs.
- `src/murtaugh/bpy_scripts/`
  - `analyze.py` — verts/faces, watertightness, islands, **organic vs hard-surface** classification
    (curvature/face-angle distribution), symmetry plane, hard-edge map, existing-UV report.
  - `unwrap_bpy.py` — Smart UV Project / Unwrap(SLIM/ABF) / Pack Islands; mark seams from hints.
  - `validate_uv.py` — THE METRIC LAYER (below). Pure bpy + numpy, no engine dep.
  - `render_check.py` — checker-texture + UV-layout render (final vision sanity only).
- `src/murtaugh/engines/`
  - `xatlas_unwrap.py` — primary: xatlas-python `parametrize()`; returns UVs + `utilization`.
  - (later) `bff_chart.py`, `partuv/` (optional, gated).
- No cloud GPU needed for the deterministic core (xatlas + bpy are CPU). A GPU pod is only needed if
  we add PartUV (PyTorch). So unlike riggs, Murtaugh's core runs fully local — cheaper, simpler.

## The metric layer (validate_uv.py) — Murtaugh's moat
Compute per-triangle from the map Jacobian J (σ₁≥σ₂), aggregate area-weighted. Output a structured
JSON vector the LLM reads (no screenshots):
```
{
  "gates": { "flipped_triangles": 0, "overlap_area_frac": 0.0 },     # both must pass = bakeable
  "distortion": {
    "symmetric_dirichlet_mean": ..., "stretch_L2_rms": ..., "stretch_Linf_max": ...,
    "conformal_mean": ..., "conformal_max": ..., "area_distortion_var": ...
  },
  "layout": { "packing_efficiency": ..., "texel_density_cv": ..., "island_count": ..., "seam_length": ... },
  "verdict": "bakeable" | "fails_gates" | "high_distortion"
}
```
- Hard gates (binary): **0 flipped triangles**, **overlap ≈ 0**. Fail either → not bakeable, must redo.
- Primary scalar to minimize/compare engines on: **symmetric Dirichlet** (catches stretch + folds).
- Also report Sander **L2/L∞ stretch**, conformal σ₁/σ₂, area variance, packing %, texel-density CV.
- Implementation: pull per-loop UV + per-face 3D positions via bpy, build J, SVD per triangle with
  numpy. Overlap via island rasterization to a grid (fast, good enough) or triangle intersection.

## LLM tool surface (sketch — design via the agentic-tooling skill before finalizing)
- `analyze_mesh(file) -> {tris, organic|hardsurface, symmetry, hard_edges, has_uvs}`
- `unwrap(file, method, seam_hints?, pack_opts?) -> uv result + engine` (method ∈ xatlas|slim|abf|smart)
- `validate_uv(file) -> the metric vector above` (the gate)
- `render_uv_check(file) -> checker render + layout png` (final vision sanity)
The LLM loop: analyze → choose method by mesh type (hard-surface→xatlas/smart; organic→bpy SLIM with
symmetry-aware seam hints) → unwrap → validate → if gates fail or distortion high, change strategy and
retry → render check. Same "orchestrate + verify on structured data" pattern as riggs.

## Seam hints (the semantic part the LLM adds)
Deterministic landmark/symmetry detection (reuse riggs' approach) finds limbs, symmetry plane, and
hard edges. The LLM maps mesh type + landmarks to conventional seam locations (inner arms/legs, behind
ears, under the chin, hardware panel lines). Hints become marked seams; the engine flattens. For noisy
AI character meshes where heuristics fail, PartUV (part-aware) is the optional escape hatch.

## First build steps
1. Lift `blender_runner.py` from riggs.
2. `validate_uv.py` FIRST (the moat) — so every later step is measurable. Test on a known-UV'd mesh.
3. `xatlas_unwrap.py` baseline — unwrap the datastorm Guard (or any test mesh), score with validate_uv.
4. `unwrap_bpy.py` (SLIM + Pack Islands) — compare metrics vs xatlas on organic.
5. LLM orchestration + the `analyze`/seam-hint layer.
6. Evaluate PartUV (verify license/Objaverse terms) as an optional engine.

## Open questions
- Decimation policy for >100k-face AI meshes before xatlas (known failure mode).
- Texel-density target: fixed px/m, or relative? (game-pipeline dependent.)
- How much seam-hint intelligence is worth it vs just letting xatlas auto-chart + scoring the result.
