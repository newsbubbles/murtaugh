"""render_check.py — checker/UV-grid render of a mesh (final vision sanity).

Applies a UV-grid test image through the mesh's UVs and renders ortho views. Warped or
uneven grid squares = distortion / non-uniform texel density, visible at a glance.

Args JSON: {"file": mesh, "out_dir": dir, "views": ["front","side"], "res": 800,
            "grid": "UV_GRID"|"COLOR_GRID"}
Run via blender_runner.py. Emits MURTAUGH_RESULT.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

RESULT_BEGIN = "MURTAUGH_RESULT_BEGIN"
RESULT_END = "MURTAUGH_RESULT_END"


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


def bbox(objs):
    mn = Vector((1e18,) * 3); mx = Vector((-1e18,) * 3)
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
    return mn, mx


def main():
    args = get_args()
    out_dir = args.get("out_dir", os.path.dirname(args["file"]))
    views = args.get("views", ["front", "side"])
    res = int(args.get("res", 800))
    result = {"ok": False, "written": []}
    try:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        import_file(args["file"])
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]

        img = bpy.data.images.new("uvcheck", 1024, 1024)
        img.generated_type = args.get("grid", "UV_GRID")
        mat = bpy.data.materials.new("uvcheck")
        mat.use_nodes = True
        nt = mat.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        bsdf = nt.nodes.get("Principled BSDF")
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        for m in meshes:
            m.data.materials.clear()
            m.data.materials.append(mat)

        sc = bpy.context.scene
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.display.shading.light = "FLAT"
        sc.display.shading.color_type = "TEXTURE"
        sc.render.resolution_x = sc.render.resolution_y = res
        sc.render.image_settings.file_format = "PNG"

        mn, mx = bbox(meshes)
        center = (mn + mx) / 2
        size = mx - mn
        dist = max(size) * 3 + 1
        base = os.path.splitext(os.path.basename(args["file"]))[0]
        os.makedirs(out_dir, exist_ok=True)
        for view in views:
            for c in [o for o in bpy.data.objects if o.type == "CAMERA"]:
                bpy.data.objects.remove(c, do_unlink=True)
            cam_d = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cam_d)
            sc.collection.objects.link(cam); sc.camera = cam
            cam_d.type = "ORTHO"
            if view == "side":
                cam.location = (center.x + dist, center.y, center.z)
                cam.rotation_euler = (math.radians(90), 0, math.radians(90))
                cam_d.ortho_scale = max(size.y, size.z) * 1.15
            else:
                cam.location = (center.x, center.y - dist, center.z)
                cam.rotation_euler = (math.radians(90), 0, 0)
                cam_d.ortho_scale = max(size.x, size.z) * 1.15
            fp = os.path.join(out_dir, f"{base}_check_{view}.png")
            sc.render.filepath = fp
            bpy.ops.render.render(write_still=True)
            result["written"].append(fp)
        result["ok"] = True
    except Exception as e:
        import traceback
        result["error"] = str(e); result["traceback"] = traceback.format_exc()
    print(RESULT_BEGIN)
    print(json.dumps(result))
    print(RESULT_END)


if __name__ == "__main__":
    main()
