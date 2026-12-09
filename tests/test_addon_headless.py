# Headless addon test — run INSIDE Blender (bpy), not system python.
#
# Usage:
#   blender -b --python tests/test_addon_headless.py -- /tmp/mcp-muse-test/
#
# What it does (in-process, no socket needed):
#   1. Loads addon/blender_mcp_muse.py directly and registers it.
#   2. Calls the addon dispatcher for: ping, clear_scene, create_primitive
#      (cube), apply_pbr_material, setup_studio_lighting (+ light aim
#      check), setup_camera, get_scene_info, execute_code,
#      look (Workbench screenshot).
#   3. Renders one Eevee frame (320x180) to the output dir.
#   4. Writes result.json + the PNGs into the output dir and prints
#      PASS/FAIL lines. Exit code is in result.json (blender -b keeps
#      running the script to the end, so the file is the verdict).
#
# Note: Blender's own Python writes files here (renders do the same in
# this sandbox). System python3 in an exec session cannot write files —
# that is a sandbox quirk, not a Blender problem.

import json
import os
import sys
import traceback

import bpy

OUT_DIR = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/mcp-muse-test"
ADDON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "..", "addon", "blender_mcp_muse.py")
ADDON_PATH = os.path.normpath(ADDON_PATH)

results = []


def check(name, cond, detail=""):
    results.append({"name": name, "pass": bool(cond), "detail": str(detail)[:300]})
    print(("PASS " if cond else "FAIL ") + name + ((" — " + str(detail)[:200]) if detail else ""))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Load the addon module directly (no install step needed for the test).
    import importlib.util
    spec = importlib.util.spec_from_file_location("blender_mcp_muse", ADDON_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["blender_mcp_muse"] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # noqa: BLE001
        check("addon module loads", False, traceback.format_exc(limit=3))
        _finish()
        return
    check("addon module loads", True, "blender_mcp_muse %s" % (mod.bl_info["version"],))

    try:
        mod.register()
        check("addon register()", True)
    except Exception:  # noqa: BLE001
        check("addon register()", False, traceback.format_exc(limit=3))
        _finish()
        return

    dispatch = mod.dispatch

    # 2. ping + clear_scene (fresh start: default Cube/Light/Camera gone,
    # so the demo render shows only what Muse creates).
    r = dispatch({"type": "ping", "params": {}, "id": "t1"})
    check("ping", r.get("status") == "ok" and r.get("result", {}).get("blender_version", "").startswith("4.5"),
          r.get("result"))
    r = dispatch({"type": "clear_scene", "params": {}, "id": "t1b"})
    check("clear_scene empties scene",
          r.get("status") == "ok" and len(bpy.data.objects) == 0,
          r.get("result", r.get("error")))

    # 3. create a cube + PBR material
    r = dispatch({"type": "create_primitive",
                  "params": {"kind": "cube", "location": [0, 0, 1], "scale": [1, 1, 1], "name": "MuseCube"},
                  "id": "t2"})
    check("create_primitive cube", r.get("status") == "ok" and r.get("result", {}).get("name") == "MuseCube",
          r.get("result", r.get("error")))
    r = dispatch({"type": "apply_pbr_material",
                  "params": {"object": "MuseCube", "base_color": [0.8, 0.2, 0.2],
                             "metallic": 0.0, "roughness": 0.5, "subsurface": 0.2},
                  "id": "t3"})
    check("apply_pbr_material", r.get("status") == "ok", r.get("result", r.get("error")))

    # 4. studio lighting + camera (+ light aim check: each light's -Z axis
    # must point at the target; no dead constraints allowed)
    r = dispatch({"type": "setup_studio_lighting", "params": {"target": [0, 0, 1]}, "id": "t4"})
    check("setup_studio_lighting (3-point + rim)",
          r.get("status") == "ok" and len(r.get("result", {}).get("lights", [])) == 3,
          r.get("result", r.get("error")))
    import mathutils
    bpy.context.view_layer.update()  # matrix_world is stale until evaluated
    aim_ok, aim_detail = True, ""
    for lname in ("MuseLight_Key", "MuseLight_Fill", "MuseLight_Rim"):
        light = bpy.data.objects.get(lname)
        if light is None or len(light.constraints) != 0:
            aim_ok, aim_detail = False, "%s missing or has constraints" % lname
            break
        z_axis = light.matrix_world.to_quaternion() @ mathutils.Vector((0, 0, -1))
        to_target = (mathutils.Vector((0, 0, 1)) - light.location).normalized()
        dot = z_axis.dot(to_target)
        if dot < 0.99:
            aim_ok, aim_detail = False, "%s aim dot=%.3f" % (lname, dot)
            break
    check("lights aimed at target (dot>0.99, no constraints)", aim_ok, aim_detail or "key/fill/rim all aimed")
    r = dispatch({"type": "setup_camera",
                  "params": {"lens": 50, "location": [4, -6, 3], "target": [0, 0, 1]},
                  "id": "t5"})
    check("setup_camera 50mm", r.get("status") == "ok" and r.get("result", {}).get("lens") == 50,
          r.get("result", r.get("error")))

    # 5. scene info + execute_code
    r = dispatch({"type": "get_scene_info", "params": {}, "id": "t6"})
    names = [o["name"] for o in r.get("result", {}).get("objects", [])]
    check("get_scene_info lists MuseCube", "MuseCube" in names, names)
    r = dispatch({"type": "execute_code",
                  "params": {"code": "import bpy\nbpy.data.objects['MuseCube'].location.z = 1.5"},
                  "id": "t7"})
    check("execute_code (move cube)",
          r.get("status") == "ok" and abs(bpy.data.objects["MuseCube"].location.z - 1.5) < 1e-6,
          r.get("result", r.get("error")))

    # 6. unknown command -> clean error
    r = dispatch({"type": "no_such_command", "params": {}, "id": "t8"})
    check("unknown command -> clean error", r.get("status") == "error", r.get("error"))

    # 7. look screenshot + Eevee render
    look_path = os.path.join(OUT_DIR, "look.png")
    r = dispatch({"type": "look", "params": {"filepath": look_path, "width": 640, "height": 360}, "id": "t9"})
    check("look screenshot", r.get("status") == "ok" and os.path.exists(look_path),
          r.get("result", r.get("error")))
    render_path = os.path.join(OUT_DIR, "eevee-test.png")
    r = dispatch({"type": "render_image",
                  "params": {"filepath": render_path, "engine": "BLENDER_EEVEE_NEXT",
                             "width": 320, "height": 180},
                  "id": "t10"})
    check("render_image Eevee 320x180",
          r.get("status") == "ok" and os.path.exists(render_path) and os.path.getsize(render_path) > 1000,
          r.get("result", r.get("error")))

    # 8. save .blend
    blend_path = os.path.join(OUT_DIR, "test.blend")
    r = dispatch({"type": "save_blend", "params": {"filepath": blend_path}, "id": "t11"})
    check("save_blend", r.get("status") == "ok" and os.path.exists(blend_path),
          r.get("result", r.get("error")))

    mod.unregister()
    check("addon unregister()", True)
    _finish()


def _finish():
    n_pass = sum(1 for r in results if r["pass"])
    summary = {"total": len(results), "passed": n_pass, "checks": results}
    with open(os.path.join(OUT_DIR, "result.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print("ADDON TEST: %d/%d PASS" % (n_pass, len(results)))


if __name__ == "__main__" or True:
    main()
