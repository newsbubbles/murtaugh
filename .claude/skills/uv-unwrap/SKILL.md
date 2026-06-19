---
name: uv-unwrap
description: Automatically UV-unwrap a 3D mesh and verify the result with objective quality metrics (not screenshots). Use when a mesh needs UVs before texturing — especially AI-generated meshes (Hunyuan3D, Tripo, Meshy, Rodin) which ship garbage or no UVs — or when the user asks to unwrap, re-unwrap, fix UVs, check UV distortion/overlap, or make a mesh "texture-ready". This is Murtaugh (riggs's sibling: riggs rigs, Murtaugh flattens). Triggers: "unwrap this", "UV unwrap", "fix the UVs", "make it textureable", "check UV distortion", "is this mesh bakeable".
---

# uv-unwrap (Murtaugh)

Unwrap a mesh's UVs with deterministic engines and judge the result with hard metrics — no
vision/screenshots. Lives at `D:/murtaugh`. **CPU-only, fully local, no GPU.**

## The one command
```
cd D:/murtaugh
python src/murtaugh/murtaugh.py auto <mesh.glb|fbx|obj> out/unwrapped.glb
```
`auto` tries several strategies (xatlas, bpy Smart UV, bpy SLIM with tuned seams), validates each with
the metric layer, and writes the best **bakeable** one. Returns a ranking with each engine's score,
island count, distortion, and packing. xatlas is usually the winner.

## Per-step tools (for finer control / agent loops)
```
python src/murtaugh/murtaugh.py analyze  <mesh>            # tris, organic-vs-hard-surface, has_uvs
python src/murtaugh/murtaugh.py unwrap   <mesh> <out.glb> --engine xatlas|smart|slim|abf|conformal [--sharp_deg 60] [--margin 0.003]
python src/murtaugh/murtaugh.py validate <mesh>            # the metric vector (the gate)
python src/murtaugh/murtaugh.py render   <mesh> <out_dir>  # checker-texture render (visual sanity)
python src/murtaugh/uv_layout.py <mesh> <out.png> "title"  # 2D UV-island image
```

## What "good" means (the metric layer = the moat)
`validate` returns structured JSON, no eyeballing:
- **Hard gates (must pass to be bakeable):** `flipped_triangles == 0`, `overlap_frac ~ 0`.
- **Distortion:** `symmetric_dirichlet` (4.0 = perfect isometric; aim < ~4.2), Sander `stretch_L2`/`L∞`,
  `conformal`, `area_cv` (texel-density uniformity).
- **Layout:** `packing_efficiency` (higher = less wasted space), `island_count` (fewer = fewer seams).
The `auto` score = isometric-ness + wasted-space + a fragmentation penalty; bakeable gate is non-negotiable.

## Engines (deterministic; see notes/01-landscape.md)
- **xatlas** (MIT) — primary; seam + unwrap + pack in one call. Best all-rounder. Pre-`--decimate` >100k-face meshes.
- **bpy** Smart UV / SLIM / ABF / conformal via headless Blender (needs Blender; `$MURTAUGH_BLENDER` or auto-found).
  SLIM gives lowest distortion but seam threshold matters a lot: low `sharp_deg` over-fragments noisy AI
  meshes (use ~60). `auto` already tunes this.

## Gotchas (handled)
- Fold detection is PER-ISLAND (each chart is oriented independently; a global winding test misfires).
- symmetric Dirichlet needs global UV scale normalized to 3D area (so 4.0 == isometric).
- Seam strategy dominates packing far more than the flattening algorithm does.

## Pipeline
`mesh-gen -> Murtaugh (UV) -> texture -> riggs (rig) -> animate`. Pairs with the riggs project.
Optional future ML engine (PartUV) is the only part that would need a GPU — it would reuse riggs'
RunPod harness; everything here runs local.
