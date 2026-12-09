# Run the addon socket server headless and keep Blender alive.
#
# Usage:
#   blender -b --python tests/run_addon_server.py -- /tmp/mcp-muse-test/ [port]
#
# Registers the addon, starts its TCP server, then idles so an MCP
# client (or a test script) can connect over the socket. Writes
# server-ready.json into the output dir once the server is up.
# Stop it by killing the Blender process.
#
# This is a TEST harness, not a production setup: on a real machine,
# open Blender normally and use Sidebar N > Muse MCP > Start.

import json
import os
import sys
import time

import bpy

OUT_DIR = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/mcp-muse-test"
PORT = int(sys.argv[sys.argv.index("--") + 2]) if len(sys.argv) > sys.argv.index("--") + 2 else 9877
ADDON_PATH = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                           "..", "addon", "blender_mcp_muse.py"))

os.makedirs(OUT_DIR, exist_ok=True)

import importlib.util
spec = importlib.util.spec_from_file_location("blender_mcp_muse", ADDON_PATH)
mod = importlib.util.module_from_spec(spec)
sys.modules["blender_mcp_muse"] = mod
spec.loader.exec_module(mod)
mod.register()

# register() autostart may have used prefs; make sure OUR port is serving.
if not mod._server_running:
    mod.start_server("127.0.0.1", PORT)

with open(os.path.join(OUT_DIR, "server-ready.json"), "w") as f:
    json.dump({"host": "127.0.0.1", "port": PORT,
               "blender_version": ".".join(str(v) for v in bpy.app.version)}, f)

print("MUSE MCP ADDON SERVER READY on 127.0.0.1:%d (pid kept alive)" % PORT)
sys.stdout.flush()

# Keep Blender alive: the socket thread runs in the background.
# The main thread pumps queued requests (timers do not fire in
# `blender -b`, so the pump loop lives here, not in a timer).
while True:
    mod.pump_forever()
