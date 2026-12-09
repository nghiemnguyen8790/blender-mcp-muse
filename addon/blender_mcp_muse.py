# Blender MCP for Muse — Blender addon
# File: addon/blender_mcp_muse.py
# A single-file Blender addon: opens a TCP socket server on localhost
# (default port 9877) and executes JSON commands from the MCP server.
# The socket thread only receives requests: every command is executed on
# Blender's MAIN thread (bpy.context / bpy.ops only work there -- in
# headless mode a worker thread raises AttributeError on active_object
# and silently drops data edits). A queue + pump hands requests to the
# main thread: bpy.app.timers in the GUI, pump_forever() in headless.
# NOTE: like every Blender MCP bridge, code runs inside Blender's process.
# Only connect to localhost, and only run code you trust. The MCP server
# validates code first when safe mode is on (default).
#
# Install: Edit > Preferences > Add-ons > Install... > pick this file,
# then enable "Interface: Muse MCP for Blender".
# Or: python -m blender_mcp_muse install-addon (see server/ package).
# Requires Blender 3.0+ (developed and tested on Blender 4.5.0).

bl_info = {
    "name": "Muse MCP for Blender",
    "author": "Koda / Muse house build",
    "version": (1, 0, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar (N) > Muse MCP",
    "description": "Control Blender from Muse/Koda over MCP: scene, PBR materials, "
                   "studio lighting, camera, Eevee/Cycles render, QA screenshots.",
    "category": "Interface",
}

import json
import queue
import socket
import threading
import traceback

import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup

ADDON_NAME = "blender_mcp_muse"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 9877

_server_thread = None
_server_socket = None
_server_running = False
_server_lock = threading.Lock()
# Requests waiting for the main thread: (request dict, result box, done event).
_request_queue = queue.Queue()


# ---------------------------------------------------------------------------
# Command handlers (run inside Blender)
# ---------------------------------------------------------------------------

def _obj_dict(obj):
    mats = [m.name if m else None for m in obj.data.materials] \
        if hasattr(obj.data, "materials") else []
    return {
        "name": obj.name,
        "type": obj.type,
        "location": [round(v, 3) for v in obj.location],
        "dimensions": [round(v, 3) for v in obj.dimensions],
        "materials": mats,
    }


def cmd_ping(params):
    return {
        "addon": "blender_mcp_muse",
        "version": ".".join(str(v) for v in bl_info["version"]),
        "blender_version": ".".join(str(v) for v in bpy.app.version),
        "objects": len(bpy.data.objects),
    }


def cmd_get_scene_info(params):
    scene = bpy.context.scene
    out = {
        "scene": scene.name,
        "objects": [_obj_dict(o) for o in bpy.data.objects],
        "camera": scene.camera.name if scene.camera else None,
        "render_engine": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "frame": [scene.frame_start, scene.frame_end, scene.frame_current],
    }
    if params.get("root"):
        name = params["root"]
        obj = bpy.data.objects.get(name)
        if obj is None:
            raise ValueError("object not found: %s" % name)
        out["object"] = _obj_dict(obj)
    return out


def cmd_execute_code(params):
    code = params.get("code", "")
    if not code.strip():
        raise ValueError("empty code")
    namespace = {"bpy": bpy}
    exec(compile(code, "<muse-mcp>", "exec"), namespace)
    return {"executed": True, "lines": len(code.splitlines())}


def cmd_create_primitive(params):
    kind = params.get("kind", "cube").lower()
    loc = params.get("location", [0, 0, 0])
    scale = params.get("scale", [1, 1, 1])
    name = params.get("name")
    ops = {
        "cube": bpy.ops.mesh.primitive_cube_add,
        "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
        "cylinder": bpy.ops.mesh.primitive_cylinder_add,
        "cone": bpy.ops.mesh.primitive_cone_add,
        "torus": bpy.ops.mesh.primitive_torus_add,
        "plane": bpy.ops.mesh.primitive_plane_add,
        "monkey": bpy.ops.mesh.primitive_monkey_add,
    }
    if kind not in ops:
        raise ValueError("unknown primitive: %s (cube/sphere/cylinder/cone/torus/plane/monkey)" % kind)
    ops[kind](location=loc)
    obj = bpy.context.active_object
    obj.scale = scale
    if name:
        obj.name = name
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _obj_dict(obj)


def _principled_material(name, base_color, metallic, roughness,
                         subsurface=0.0, subsurface_color=(0.8, 0.3, 0.25)):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = float(subsurface)
    if "Subsurface Color" in bsdf.inputs and subsurface > 0:
        bsdf.inputs["Subsurface Color"].default_value = (*subsurface_color, 1.0)
    return mat


def cmd_apply_pbr_material(params):
    target = params.get("object")
    if not target:
        raise ValueError("params.object is required")
    obj = bpy.data.objects.get(target)
    if obj is None:
        raise ValueError("object not found: %s" % target)
    mat = _principled_material(
        params.get("material_name", "MuseMat_%s" % target),
        params.get("base_color", [0.8, 0.8, 0.8]),
        params.get("metallic", 0.0),
        params.get("roughness", 0.5),
        params.get("subsurface", 0.0),
    )
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return {"object": obj.name, "material": mat.name}


def cmd_setup_studio_lighting(params):
    """3-point + rim, house beauty checklist (local-blender-agent-skills §a).
    Key 400W warm at 45 deg, fill ~25% opposite, rim 600W behind.
    Each light is aimed at the target by rotation (same to_track_quat
    math as the camera) -- no constraint and no helper object, so the
    aim can never go stale. Returns the created light names.
    Existing Muse lights are removed first.
    """
    import mathutils
    for obj in list(bpy.data.objects):
        if obj.name.startswith("MuseLight_"):
            bpy.data.objects.remove(obj, do_unlink=True)
    target = mathutils.Vector(params.get("target", [0, 0, 1]))

    def _aimed(name, location, energy, size, color):
        data = bpy.data.lights.new(name=name, type="AREA")
        data.energy = float(energy)
        data.shape = "DISK"
        data.size = float(size)
        data.color = color
        obj = bpy.data.objects.new(name=name, object_data=data)
        bpy.context.collection.objects.link(obj)
        obj.location = location
        direction = target - mathutils.Vector(location)
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return obj

    key = _aimed("MuseLight_Key", (2.5, -2.5, 3.5),
                 params.get("key_energy", 400), 2.5, (1.0, 0.9, 0.75))
    fill = _aimed("MuseLight_Fill", (-2.5, -1.5, 2.0),
                  params.get("fill_energy", 110), 2.0, (0.9, 0.95, 1.0))
    rim = _aimed("MuseLight_Rim", (0.5, 3.0, 3.0),
                 params.get("rim_energy", 600), 1.5, (1.0, 0.95, 0.85))
    return {"lights": [key.name, fill.name, rim.name]}


def cmd_clear_scene(params):
    """Delete every object in the current scene (fresh start).
    Does NOT touch the .blend file on disk until save_blend is called.
    Use first in a new scene so Blender's default Cube/Light/Camera
    do not stack under the objects Muse creates.
    """
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    return {"objects": len(bpy.data.objects)}


def cmd_setup_camera(params):
    """Portrait camera: 50mm default, 85mm for close-up. DOF optional."""
    import mathutils
    lens = float(params.get("lens", 50))
    location = params.get("location", [4, -6, 3])
    target = params.get("target", [0, 0, 1])
    name = params.get("name", "MuseCamera")
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens = lens
    cam = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = location
    # Look at target.
    direction = mathutils.Vector(target) - mathutils.Vector(location)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    if params.get("dof", False):
        cam_data.dof.use_dof = True
        cam_data.dof.focus_distance = direction.length
        cam_data.dof.aperture_fstop = float(params.get("fstop", 2.8))
    return {"camera": cam.name, "lens": lens, "location": location}


def cmd_render_image(params):
    scene = bpy.context.scene
    engine = params.get("engine", "BLENDER_EEVEE_NEXT")
    if engine not in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"):
        raise ValueError("unknown engine: %s" % engine)
    scene.render.engine = engine
    scene.render.resolution_x = int(params.get("width", 1280))
    scene.render.resolution_y = int(params.get("height", 720))
    scene.render.resolution_percentage = 100
    if engine == "CYCLES":
        scene.cycles.samples = int(params.get("samples", 64))
        scene.cycles.use_denoising = True
        try:
            scene.view_settings.view_transform = "AgX"
        except Exception:
            pass
    filepath = params.get("filepath")
    if not filepath:
        raise ValueError("params.filepath is required")
    scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)
    return {"filepath": filepath,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "engine": engine}


def cmd_look(params):
    """Quick viewport-style screenshot (Workbench, low res) for QA."""
    p = dict(params)
    p["engine"] = "BLENDER_WORKBENCH"
    p.setdefault("width", 640)
    p.setdefault("height", 360)
    return cmd_render_image(p)


def cmd_save_blend(params):
    filepath = params.get("filepath")
    if not filepath:
        raise ValueError("params.filepath is required")
    bpy.ops.wm.save_as_mainfile(filepath=filepath)
    return {"filepath": filepath}


COMMANDS = {
    "ping": cmd_ping,
    "get_scene_info": cmd_get_scene_info,
    "execute_code": cmd_execute_code,
    "create_primitive": cmd_create_primitive,
    "apply_pbr_material": cmd_apply_pbr_material,
    "setup_studio_lighting": cmd_setup_studio_lighting,
    "setup_camera": cmd_setup_camera,
    "render_image": cmd_render_image,
    "look": cmd_look,
    "save_blend": cmd_save_blend,
    "clear_scene": cmd_clear_scene,
}


def dispatch(request):
    req_id = request.get("id")
    ctype = request.get("type")
    params = request.get("params") or {}
    if ctype not in COMMANDS:
        return {"status": "error", "id": req_id,
                "error": "unknown command: %s (known: %s)" % (ctype, ", ".join(sorted(COMMANDS)))}
    try:
        with _server_lock:
            result = COMMANDS[ctype](params)
        return {"status": "ok", "id": req_id, "result": result}
    except Exception as exc:  # noqa: BLE001 - report everything back to the client
        return {"status": "error", "id": req_id,
                "error": "%s: %s" % (type(exc).__name__, exc),
                "traceback": traceback.format_exc(limit=3)}


# ---------------------------------------------------------------------------
# Main-thread pump: socket threads must never call bpy themselves.
# ---------------------------------------------------------------------------

def _pump_requests():
    """Run every queued request on the calling (main) thread."""
    while True:
        try:
            request, box, done = _request_queue.get_nowait()
        except queue.Empty:
            return
        try:
            box["reply"] = dispatch(request)
        except Exception as exc:  # noqa: BLE001 - never kill the pump
            box["reply"] = {"status": "error", "id": request.get("id"),
                            "error": "%s: %s" % (type(exc).__name__, exc)}
        finally:
            done.set()


def _pump_timer():
    """bpy.app.timers callback for the GUI: drain the queue, stay alive."""
    _pump_requests()
    return 0.05


def pump_forever():
    """Headless main-thread loop (tests/run_addon_server.py): timers do
    not fire in `blender -b`, so the script's own loop is the pump."""
    import time
    while True:
        _pump_requests()
        time.sleep(0.05)


# ---------------------------------------------------------------------------
# Socket server
# ---------------------------------------------------------------------------

def _handle_client(conn):
    try:
        buf = b""
        while True:
            chunk = conn.recv(65536)
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    request = json.loads(line.decode("utf-8"))
                except Exception as exc:  # noqa: BLE001
                    reply = {"status": "error", "error": "bad JSON: %s" % exc}
                else:
                    # Hand the request to the main thread and wait.
                    box = {}
                    done = threading.Event()
                    _request_queue.put((request, box, done))
                    if not done.wait(timeout=300):
                        reply = {"status": "error", "id": request.get("id"),
                                 "error": "timeout waiting for Blender main thread"}
                    else:
                        reply = box.get("reply", {"status": "error", "id": request.get("id"),
                                                  "error": "no reply from Blender main thread"})
                conn.sendall((json.dumps(reply) + "\n").encode("utf-8"))
    except Exception:  # noqa: BLE001 - a dead client must not kill the server
        pass
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass


def _serve(host, port):
    global _server_socket, _server_running
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(5)
    srv.settimeout(1.0)
    _server_socket = srv
    _server_running = True
    while _server_running:
        try:
            conn, _addr = srv.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        threading.Thread(target=_handle_client, args=(conn,), daemon=True).start()
    try:
        srv.close()
    except Exception:  # noqa: BLE001
        pass
    _server_running = False


def start_server(host=DEFAULT_HOST, port=DEFAULT_PORT):
    global _server_thread
    if _server_running:
        return False
    _server_thread = threading.Thread(target=_serve, args=(host, port), daemon=True)
    _server_thread.start()
    # GUI main loop: a timer drains the request queue on the main thread.
    # (In `blender -b` timers never fire -- run pump_forever() instead.)
    try:
        bpy.app.timers.register(_pump_timer, first_interval=0.05, persistent=True)
    except Exception:  # noqa: BLE001 - headless: no timer, use pump_forever()
        pass
    return True


def stop_server():
    global _server_running, _server_socket
    _server_running = False
    try:
        bpy.app.timers.unregister(_pump_timer)
    except Exception:  # noqa: BLE001 - timer was never registered
        pass
    if _server_socket is not None:
        try:
            _server_socket.close()
        except Exception:  # noqa: BLE001
            pass
    return True


# ---------------------------------------------------------------------------
# Blender UI: preferences + N-panel
# ---------------------------------------------------------------------------

class MuseMCPPreferences(bpy.types.AddonPreferences):
    bl_idname = __name__

    host: StringProperty(name="Host", default=DEFAULT_HOST)
    port: IntProperty(name="Port", default=DEFAULT_PORT, min=1, max=65535)
    autostart: BoolProperty(name="Start server when Blender opens", default=True)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "host")
        layout.prop(self, "port")
        layout.prop(self, "autostart")


class MUSEMCP_OT_start(Operator):
    bl_idname = "muse_mcp.start_server"
    bl_label = "Start Muse MCP Server"
    bl_description = "Start the TCP server so Muse can control this Blender"

    def execute(self, context):
        prefs = context.preferences.addons[__name__].preferences
        ok = start_server(prefs.host, prefs.port)
        self.report({"INFO"}, "Muse MCP server started" if ok else "Server already running")
        return {"FINISHED"}


class MUSEMCP_OT_stop(Operator):
    bl_idname = "muse_mcp.stop_server"
    bl_label = "Stop Muse MCP Server"

    def execute(self, context):
        stop_server()
        self.report({"INFO"}, "Muse MCP server stopped")
        return {"FINISHED"}


class MUSEMCP_PT_panel(Panel):
    bl_label = "Muse MCP"
    bl_idname = "MUSEMCP_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Muse MCP"

    def draw(self, context):
        layout = self.layout
        prefs = context.preferences.addons[__name__].preferences
        layout.prop(prefs, "host")
        layout.prop(prefs, "port")
        row = layout.row()
        row.label(text="Server: " + ("RUNNING" if _server_running else "stopped"))
        row = layout.row()
        row.operator("muse_mcp.start_server")
        row.operator("muse_mcp.stop_server")
        layout.label(text="Muse talks to Blender on this port.")
        layout.label(text="Keep it on localhost.")


classes = (MuseMCPPreferences, MUSEMCP_OT_start, MUSEMCP_OT_stop, MUSEMCP_PT_panel)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    try:
        prefs = bpy.context.preferences.addons[__name__].preferences
        if prefs.autostart:
            start_server(prefs.host, prefs.port)
    except Exception:  # noqa: BLE001 - headless/test loads may have no prefs yet
        pass


def unregister():
    stop_server()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
