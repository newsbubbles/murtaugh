"""unwrap_bpy.py — Murtaugh's Blender unwrap tier (organic/quality).

Methods:
  smart      -> Smart UV Project (auto angle-based seams; no manual seams needed)
  slim       -> sharp-edge seams + Unwrap(MINIMUM_STRETCH)  (Blender 4.3+ SLIM)
  abf        -> sharp-edge seams + Unwrap(ANGLE_BASED)
  conformal  -> sharp-edge seams + Unwrap(CONFORMAL / LSCM)
Then Pack Islands. Exports a GLB with the new UVs.

Args JSON: {"file": in, "output": out.glb, "method": "smart|slim|abf|conformal",
            "margin": 0.003, "sharp_deg": 40}
Run via blender_runner.py. Emits a MURTAUGH_RESULT block.
"""
import json
import math
import os
import sys

import bpy

RESULT_BEGIN = "MURTAUGH_RESULT_BEGIN"
RESULT_END = "MURTAUGH_RESULT_END"
UNWRAP = {"slim": "MINIMUM_STRETCH", "abf": "ANGLE_BASED", "conformal": "CONFORMAL"}


def get_args():
    a = sys.argv
    return json.loads(a[a.index("--") + 1]) if "--" in a else {}


def import_file(path):
    e = os.path.splitext(path)[1].lower()
    if e == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif e in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif e == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    else:
        raise ValueError(f"unsupported: {e}")


def main():
    args = get_args()
    method = args.get("method", "smart")
    margin = float(args.get("margin", 0.003))
    out = {"ok": False, "method": method}
    try:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        import_file(args["file"])
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        for m in meshes:
            if not m.data.uv_layers:
                m.data.uv_layers.new(name="UVMap")

        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")

        if method == "smart":
            bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin)
        elif method in UNWRAP:
            bpy.ops.mesh.select_all(action="DESELECT")
            bpy.ops.mesh.edges_select_sharp(sharpness=math.radians(float(args.get("sharp_deg", 40))))
            bpy.ops.mesh.mark_seam(clear=False)
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(method=UNWRAP[method], margin=margin)
        else:
            raise ValueError(f"unknown method {method}")

        if args.get("pack", True):
            try:
                bpy.ops.uv.pack_islands(rotate=True, margin=margin)
            except TypeError:
                bpy.ops.uv.pack_islands(margin=margin)

        bpy.ops.object.mode_set(mode="OBJECT")
        outp = args["output"]
        os.makedirs(os.path.dirname(os.path.abspath(outp)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=outp, export_format="GLB", use_selection=False)
        out.update({"ok": True, "output": outp, "mesh_count": len(meshes)})
    except Exception as e:
        import traceback
        out["error"] = str(e)
        out["traceback"] = traceback.format_exc()
    print(RESULT_BEGIN)
    print(json.dumps(out))
    print(RESULT_END)


if __name__ == "__main__":
    main()
