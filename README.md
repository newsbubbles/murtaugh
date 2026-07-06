<div align="center">

# murtaugh

### _"You unwrap it by the book, or you don't unwrap it at all."_

**Automatic UV unwrapping for any 3D mesh, driven by an AI agent through deterministic engines and hard quality metrics, never screenshots.**

Riggs's partner. Riggs rigs the character; Murtaugh lays the surface out flat. Together they take a generated mesh all the way to textured, rigged, and animated.

<img src="examples/uv/guard_checker.png" width="300" alt="the Guard with a UV-grid checker mapped through Murtaugh's unwrap"/>
<img src="examples/uv/xatlas.png" width="300" alt="the Guard's UV layout"/>

<sub>Left: UV-grid checker through Murtaugh's unwrap (even cells = low distortion). Right: the resulting UV layout.</sub>

</div>

---

## What it does

You point it at a mesh, it gives you clean, bakeable UVs and a report card. One command:

```bash
python src/murtaugh/murtaugh.py auto mesh.glb out/unwrapped.glb
```

It tries several unwrap strategies, scores each one with objective quality metrics, and writes the best **bakeable** result. No GPU, no API keys, no cloud. It runs entirely on your machine.

This matters most for **AI-generated meshes** (Hunyuan3D, TRELLIS, Tripo, Meshy, Rodin), which ship with garbage UVs or none at all. UV unwrapping is the unglamorous gate between "I generated a mesh" and "I can put a texture on it."

## Why

UV unwrapping is the same kind of problem riggs solved. Pointing an LLM at a Blender MCP and asking it to place seams and judge distortion from screenshots does not work: seam placement and distortion are continuous spatial properties of a 3D surface, a vision model can't reliably decide "cut here" or tell whether an island has 4% or 19% stretch, and verifying by screenshot is the same miserable loop that made rigging-by-vision fail.

So Murtaugh doesn't make the model look. It decomposes the problem and gives the agent solved engines plus objective numbers:

1. **Seam placement** is the hard, semantic part. The agent picks the strategy; engines execute.
2. **Flattening** is solved math (ABF / LSCM / SLIM / conformal parameterization). Run an engine.
3. **Packing** is solved. Run an engine.

The agent orchestrates and verifies on structured data. Vision gets used once, for a final checker render.

## Drive it with your Claude Code agent

Murtaugh ships a skill (`.claude/skills/uv-unwrap/`) that Claude Code auto-discovers in this repo. Just talk to your agent:

> **"Unwrap examples and tell me if it's bakeable."**

> **"Fix the UVs on this mesh and show me the layout."**

> **"Which unwrap method gives the least distortion on this character?"**

The agent runs the engines, reads back the metric vector, iterates, and hands you a textureable mesh. It knows the gotchas (seam strategy dominates packing, fold detection is per-island) because they're baked into the skill.

## How it works

```
mesh (glb/fbx/obj)
  -> analyze     (organic vs hard-surface, symmetry, existing UVs)
  -> unwrap      (engine: xatlas | bpy SLIM/Smart/ABF/conformal)
  -> validate    (structured metric vector + hard gates)   <- the moat
  -> [iterate if gates fail / distortion high]
  -> checker render (one vision sanity pass)
  -> textureable mesh
```

### Engines

| Engine | Role | License | Commercial |
|--------|------|---------|------------|
| **xatlas** (xatlas-python) | primary: seam + unwrap + pack, no deps, usually the winner | MIT | yes |
| **Blender bpy** (headless) | SLIM unwrap, Pack Islands, organic tier, stretch metrics | GPL (clean via subprocess) | yes |
| **BFF / geometry-central** | premium per-chart conformal flatten | MIT | yes |
| **PartUV** | optional, experimental: part-aware seams for noisy AI meshes | weights = Objaverse (verify) | gated |

ML isn't mature enough to lead (the strong 2025 methods have no commercially-clean weights). Murtaugh leads deterministic and treats PartUV as an experimental engine the agent can select, gated by the same metrics. See `notes/01-landscape.md`.

## The metric layer (the moat)

There is no turnkey UV-QA library out there, so standardizing this is the actual product. `validate_uv.py` computes everything from the per-triangle map Jacobian and returns a structured vector, not a screenshot:

- **Hard gates** (binary, must pass to be bakeable): zero folded triangles, island overlap ~ 0.
- **Distortion:** symmetric Dirichlet energy (4.0 = perfect isometric), Sander L2/L∞ stretch, conformal, area-distortion uniformity.
- **Layout:** packing efficiency, island count, seam length.

## See it / validate locally (free, no GPU)

```bash
python src/murtaugh/murtaugh.py analyze  mesh.glb                 # mesh classification
python src/murtaugh/murtaugh.py validate mesh.glb                 # the metric vector (the gate)
python src/murtaugh/murtaugh.py render   mesh.glb out/check       # checker-texture render
python src/murtaugh/uv_layout.py         mesh.glb out/uv.png "t"  # 2D UV-island image
```

**Proven on the datastorm Guard** (`notes/03-first-results.md`): the mesh's original Rodin UVs *fail* the bakeable gate (3 folded triangles vision would never catch). Murtaugh's `auto` produces a bakeable, near-isometric unwrap. The bake-off also showed the engines' real tradeoffs and pinned bpy's weakness to *seaming*, not flattening (bumping SLIM's seam threshold dropped its island count from 2,722 to 543).

## Pipeline fit
```
mesh-gen  ->  Murtaugh (UV)  ->  texture  ->  Riggs (rig)  ->  Getz (animate)
```
Murtaugh fills the gap between generation and texturing. Sibling project to
[riggs](https://github.com/newsbubbles/riggs) and [getz](https://github.com/newsbubbles/getz).

## Compute
The deterministic core (xatlas + bpy + validate) is **CPU-only and fully local**. The only piece that would need a GPU is the optional PartUV engine, which would reuse riggs' RunPod harness. So the cloud fallback exists exactly where it's needed and nowhere it isn't.

## Repo layout
```
src/murtaugh/
  murtaugh.py              orchestrator + CLI (analyze / unwrap / validate / render / auto)
  validate_uv.py           the metric layer (the moat)
  uv_layout.py             UV-map images
  blender_runner.py        headless Blender launcher (lifted from riggs)
  engines/xatlas_unwrap.py primary deterministic engine
  bpy_scripts/             unwrap_bpy (SLIM/Smart/ABF/conformal), render_check (checker)
.claude/skills/uv-unwrap/  the agent skill
examples/uv/               sample UV layouts + checker render
notes/                     landscape survey, architecture, first-results bake-off
```

## Setup
```bash
git clone git@github.com:newsbubbles/murtaugh.git && cd murtaugh
pip install -r requirements.txt    # xatlas, trimesh, numpy, matplotlib
# Blender (any 4.3+/5.x) on PATH or $MURTAUGH_BLENDER for the bpy tier
```

## Scope (honest)
Functional, bakeable, low-distortion, non-overlapping, well-packed UVs for AI-asset, game, and PBR pipelines, with agent-guided seams. Not artist-final hero UVs hand-authored for a marquee character. The win is good, automatic, verifiable UVs at scale, same as riggs was for rigging.

## Roadmap
- [x] Landscape survey + architecture (`notes/`)
- [x] Metric layer (the moat): `validate_uv.py`
- [x] xatlas engine + bpy tier (SLIM / Smart / ABF / conformal + Pack Islands)
- [x] Orchestrator with metric-scored `auto` strategy selection + checker render + UV-map images
- [x] `uv-unwrap` agent skill
- [ ] Evaluate PartUV as an optional semantic-seam engine (GPU; reuses riggs' RunPod harness)
- [ ] Texel-density targets + UDIM / multi-tile packing

## The family

murtaugh is the second of three Lethal Weapon siblings that take an AI-generated mesh all the
way to a living game character:

| project | job |
|---|---|
| [**riggs**](https://github.com/newsbubbles/riggs) | auto-rig + auto-weight any humanoid mesh |
| **murtaugh** | automatic UV unwrapping through deterministic engines and hard quality metrics |
| [**getz**](https://github.com/newsbubbles/getz) | make it move: browser playground + video/webcam mocap + record/loop + a bridge into the game |

Riggs rigs it, Murtaugh unwraps it, Getz gets it moving.

## Acknowledgements
[xatlas](https://github.com/jpcy/xatlas) does the heavy lifting, with [Blender](https://www.blender.org/) for the organic tier and the geometry-processing community for the parameterization math ([BFF](https://github.com/GeometryCollective/boundary-first-flattening), [geometry-central](https://github.com/nmwsharp/geometry-central), libigl). Built to be driven by [Claude Code](https://claude.com/claude-code). Sibling to [riggs](https://github.com/newsbubbles/riggs) and [getz](https://github.com/newsbubbles/getz).

## License
MIT (see [LICENSE](LICENSE)). Engines are pulled/used at runtime and carry their own licenses; the UVs you produce are yours.

---

<div align="center"><sub>Riggs handles the bones. Murtaugh handles the surface. By the book.</sub></div>
