# murtaugh

### _"You unwrap it by the book, or you don't unwrap it at all."_

**Automatic UV unwrapping for 3D meshes, driven by an LLM agent through deterministic engines and hard quality metrics, not screenshots.**

Riggs's partner. Riggs rigs; Murtaugh lays the surface out flat. Together they take a generated mesh all the way to a textured, rigged, animated character.

<p align="center">
<img src="examples/uv/guard_checker.png" width="300" alt="Guard with a UV-grid checker mapped through Murtaugh's xatlas unwrap — even cells = low distortion"/>
<img src="examples/uv/xatlas.png" width="300" alt="the Guard's UV layout (xatlas), 733 islands, bakeable"/>
</p>
<p align="center"><sub>Left: UV-grid checker through Murtaugh's unwrap (even cells = low distortion). Right: the UV layout.</sub></p>

> Status: **working.** Deterministic core (metric layer + xatlas + bpy tier + orchestrator) is built and
> proven on the datastorm Guard. One command:
> ```
> python src/murtaugh/murtaugh.py auto mesh.glb out/unwrapped.glb
> ```
> tries several strategies, validates each with hard metrics, and writes the best bakeable result.
> See `notes/03-first-results.md` for the engine bake-off.

## The problem

AI mesh generators (Hunyuan3D, TRELLIS, Tripo, Meshy, Rodin) produce meshes with **garbage UVs or none at all** — you can't texture them without re-unwrapping. UV unwrapping is the unglamorous gate between "I generated a mesh" and "I can put a texture on it."

And it's the *same kind of problem riggs solved*: pointing an LLM at a Blender MCP and asking it to place seams and judge distortion from screenshots does not work. Seam placement and distortion are continuous spatial properties of a 3D surface; a vision model can't reliably decide "cut here" or eyeball whether an island has 4% or 19% stretch. Verifying by screenshot is the same miserable, unreliable loop that made rigging-by-vision fail.

## The approach (the riggs methodology, applied)

Don't make the LLM do the geometry by looking. Decompose, then give it solved engines and objective metrics:

1. **Seam placement** — the hard, semantic part. LLM proposes seam strategy + anatomical hints (using deterministic landmark/symmetry detection, same as riggs); engines execute.
2. **Flattening** — solved math (ABF / LSCM / SLIM / conformal parameterization). Run an engine.
3. **Packing** — solved. Run an engine.

- **Deterministic engines do the math**, not vision: **xatlas** (MIT; auto seam + unwrap + pack), **Blender bpy** via subprocess (SLIM unwrap, Pack Islands, Smart UV Project), **BFF / geometry-central** for premium per-chart flattening.
- **Structured metric validation** turns "does it look right" into numbers — this is Murtaugh's moat (no turnkey UV-QA library exists). Hard gates: zero triangle flips, island overlap ≈ 0. Scores: symmetric Dirichlet energy, L2/L∞ stretch (Sander 2001), quasi-conformal distortion, area-distortion variance, packing efficiency, texel-density uniformity, island count, seam length.
- **The LLM orchestrates and verifies**: classify mesh (organic vs hard-surface) → pick engine + seam strategy + pack settings → run → read the structured metric vector → iterate. Vision is reserved for one final checker-texture render sanity pass.

## Engines (from the landscape survey — see `notes/01-landscape.md`)

| Engine | Role | License | Commercial |
|--------|------|---------|------------|
| **xatlas** (xatlas-python) | primary: seam + unwrap + pack, no deps | MIT | ✅ |
| **Blender bpy** (subprocess) | SLIM unwrap, Pack Islands, organic tier, stretch metrics | GPL (clean across process boundary) | ✅ |
| **BFF / geometry-central** | premium per-chart conformal flatten + metric math | MIT | ✅ |
| **libigl** | LSCM/ARAP/SLIM + Jacobian metric building blocks | MPL2 | ✅ |
| **PartUV** | optional: part-aware seams for noisy AI meshes | code TBD; **weights = Objaverse (verify)** | ⚠️ gated |

ML isn't mature enough to lead (no leading neural method has commercial-clean released weights; the strong 2025 ones carry Objaverse data lineage). Lead deterministic; treat PartUV as an experimental engine option the LLM can select, gated by the same metrics.

## Pipeline fit
```
mesh-gen  ->  Murtaugh (UV)  ->  texture  ->  Riggs (rig)  ->  animate
```
Murtaugh fills the gap between generation and texturing. It's the sibling project to [riggs](../riggs).

## Scope (honest)
Functional, bakeable, low-distortion, non-overlapping, well-packed UVs for AI-asset / game / PBR pipelines, with LLM-guided seams. Not artist-final hero UVs hand-authored for a marquee character. The win is "good, automatic, verifiable UVs at scale," same as riggs was for rigging.

## Roadmap
- [x] Landscape survey (`notes/01-landscape.md`)
- [x] Architecture + LLM tool surface (`notes/02-architecture.md`)
- [x] **Metric layer** (the moat): `validate_uv.py` — gates (flips, overlap) + symmetric Dirichlet, Sander stretch, conformal, area CV, packing, islands
- [x] **xatlas baseline** proven on the Guard (`notes/03-first-results.md`): Murtaugh's unwrap is *bakeable* where the original Rodin UVs weren't, with lower distortion
- [x] **bpy subprocess tier** (Smart UV / SLIM / ABF / conformal + Pack Islands) via the lifted runner — runs headless; engine bake-off in `notes/03`. Finding: xatlas is the default; bpy's weakness is *seaming* (over-fragments), not flattening.
- [x] **Orchestrator** (`murtaugh.py`: analyze / unwrap / validate / render / **auto**) — tries strategies, scores by the metric, picks the best bakeable result. Tuning SLIM's seam threshold to 60° fixed the over-seaming (2722 → 543 islands). + `uv-unwrap` agent skill.
- [x] **`render_check.py`** checker-texture render (final vision sanity) + `uv_layout.py` UV-map images
- [ ] Evaluate PartUV as an optional semantic-seam engine (GPU; would reuse riggs' RunPod harness)
- [ ] Texel-density targets + a UDIM/multi-tile packing option

## Compute
The deterministic core (xatlas + bpy + validate) is **CPU-only and runs fully local** — no GPU, no
cloud. The only piece that would need a GPU is the optional **PartUV** ML engine; when added, it reuses
[riggs](../riggs)' RunPod harness (provision a pod → run → grab the output), factored into a shared
cloud helper. So the cloud fallback exists exactly where it's needed and nowhere it isn't.
