#!/usr/bin/env python3
"""Blender MCP for Muse — MCP server (stdio, JSON-RPC 2.0, stdlib only).

Lets Muse/Koda drive a running Blender through the companion addon
(addon/blender_mcp_muse.py) over a localhost TCP socket.

Wire format: standard MCP over stdio — one JSON-RPC message per frame,
framed with `Content-Length` headers, exactly like other MCP servers.

Safe mode (default ON): every `execute_blender_code` script is checked
with ast before it is sent. Blocked: file I/O (open), subprocess/network
(os/sys/subprocess/socket/shutil/pathlib), eval/exec/compile/__import__,
input(), and attribute access to os.system / os.popen / subprocess.*.
Normal Blender work — modeling, materials, lights, camera, render, save —
is allowed. Set BLENDER_MCP_MUSE_SAFE_MODE=0 to turn it off (only do
this with code you wrote yourself).

Usage:
    python3 mcp_server.py            # stdio MCP server
    BLENDER_MCP_MUSE_PORT=9877 python3 mcp_server.py
    BLENDER_MCP_MUSE_SAFE_MODE=0 python3 mcp_server.py   # unsafe, your code only

Muse config (mcpServers entry):
    {
      "mcpServers": {
        "blender-muse": {
          "command": "python3",
          "args": ["/absolute/path/to/server/mcp_server.py"],
          "env": {"BLENDER_MCP_MUSE_SAFE_MODE": "1"}
        }
      }
    }
"""

import ast
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from blender_client import BlenderClient, BlenderError, BlenderNotReachable  # noqa: E402

SERVER_NAME = "blender-mcp-muse"
SERVER_VERSION = "1.0.0"

SAFE_MODE = os.environ.get("BLENDER_MCP_MUSE_SAFE_MODE", "1") != "0"

# ---------------------------------------------------------------------------
# Safe-mode code check (AST denylist)
# ---------------------------------------------------------------------------

BLOCKED_MODULES = {"os", "sys", "subprocess", "socket", "shutil", "pathlib",
                   "urllib", "requests", "pty", "commands", "importlib"}
BLOCKED_CALLS = {"open", "eval", "exec", "compile", "__import__", "input",
                 "breakpoint", "help"}
BLOCKED_ATTRS = {"system", "popen", "execv", "execl", "spawnl", "spawnlp",
                 "fork", "kill", "remove", "rmdir", "unlink"}


class UnsafeCodeError(ValueError):
    pass


def check_code_safe(code):
    """Raise UnsafeCodeError when the script does anything outside Blender."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise UnsafeCodeError("syntax error: %s" % exc)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif node.module:
                names = [node.module.split(".")[0]]
            for name in names:
                if name in BLOCKED_MODULES:
                    raise UnsafeCodeError("blocked import: %s (safe mode)" % name)
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in BLOCKED_CALLS:
                raise UnsafeCodeError("blocked call: %s() (safe mode)" % func.id)
            if isinstance(func, ast.Attribute) and func.attr in BLOCKED_ATTRS:
                raise UnsafeCodeError("blocked call: .%s() (safe mode)" % func.attr)
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id in BLOCKED_MODULES:
                raise UnsafeCodeError("blocked use of module: %s (safe mode)" % node.value.id)


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "name": "ping_blender",
        "description": "Check the Blender addon is reachable. Returns addon + Blender versions and object count.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_scene_info",
        "description": "Compact summary of the current Blender scene: objects (name, type, location, size, materials), camera, render engine, resolution, frame range. Pass root to drill into one object.",
        "inputSchema": {"type": "object", "properties": {
            "root": {"type": "string", "description": "Object name to inspect in detail"},
        }},
    },
    {
        "name": "clear_scene",
        "description": "Delete every object in the current scene (fresh start). Use first in a new scene so Blender's default Cube/Light/Camera do not stack under the objects Muse creates. Does not touch the .blend file on disk until save_blend.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "execute_blender_code",
        "description": "Run Blender Python (bpy) code in the live Blender. Safe mode blocks file I/O, subprocess, network and eval/exec. Keep scripts small and idempotent; save the .blend before big edits.",
        "inputSchema": {"type": "object", "properties": {
            "code": {"type": "string", "description": "Python code using bpy"},
        }, "required": ["code"]},
    },
    {
        "name": "create_primitive",
        "description": "Create a mesh primitive (cube, sphere, cylinder, cone, torus, plane, monkey) at a location with a scale.",
        "inputSchema": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["cube", "sphere", "cylinder", "cone", "torus", "plane", "monkey"]},
            "location": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] in metres"},
            "scale": {"type": "array", "items": {"type": "number"}, "description": "[sx, sy, sz]"},
            "name": {"type": "string"},
        }, "required": ["kind"]},
    },
    {
        "name": "apply_pbr_material",
        "description": "Apply a Principled BSDF PBR material to an object: base color (linear RGB 0-1), metallic, roughness, optional subsurface for skin/cloth.",
        "inputSchema": {"type": "object", "properties": {
            "object": {"type": "string"},
            "material_name": {"type": "string"},
            "base_color": {"type": "array", "items": {"type": "number"}},
            "metallic": {"type": "number"},
            "roughness": {"type": "number"},
            "subsurface": {"type": "number"},
        }, "required": ["object"]},
    },
    {
        "name": "setup_studio_lighting",
        "description": "House beauty lighting: 3-point + rim. Key area light 400W warm at 45 deg, fill ~25% opposite, rim 600W behind. Replaces previous Muse lights.",
        "inputSchema": {"type": "object", "properties": {
            "target": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] the lights aim at"},
            "key_energy": {"type": "number"},
            "fill_energy": {"type": "number"},
            "rim_energy": {"type": "number"},
        }},
    },
    {
        "name": "setup_camera",
        "description": "Create and aim a portrait camera. 50mm default, 85mm for close-ups. Optional depth of field (f-stop 2.0-2.8).",
        "inputSchema": {"type": "object", "properties": {
            "lens": {"type": "number", "description": "Focal length in mm (50 portrait, 85 close-up)"},
            "location": {"type": "array", "items": {"type": "number"}},
            "target": {"type": "array", "items": {"type": "number"}},
            "name": {"type": "string"},
            "dof": {"type": "boolean"},
            "fstop": {"type": "number"},
        }},
    },
    {
        "name": "render_image",
        "description": "Render the current scene to a PNG file. Eevee by default (fast, stylized); Cycles for beauty close-ups (slow — use on the RTX 3060 machine, never heavy Cycles in the sandbox). AgX is applied for Cycles.",
        "inputSchema": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Absolute output path, .png"},
            "engine": {"type": "string", "enum": ["BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"]},
            "width": {"type": "integer"},
            "height": {"type": "integer"},
            "samples": {"type": "integer", "description": "Cycles samples (default 64)"},
        }, "required": ["filepath"]},
    },
    {
        "name": "look",
        "description": "Quick Workbench screenshot (640x360) of the scene for visual QA. Use after every modeling/material change; look at the image before continuing.",
        "inputSchema": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Absolute output path, .png"},
            "width": {"type": "integer"},
            "height": {"type": "integer"},
        }, "required": ["filepath"]},
    },
    {
        "name": "save_blend",
        "description": "Save the current .blend file to the given path.",
        "inputSchema": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Absolute output path, .blend"},
        }, "required": ["filepath"]},
    },
]

# Tool name -> addon command name. Mostly identical, except ping_blender
# (the MCP tool name) maps to the addon's `ping` command.
TOOL_TO_COMMAND = {t["name"]: t["name"] for t in TOOLS}
TOOL_TO_COMMAND["ping_blender"] = "ping"


# ---------------------------------------------------------------------------
# MCP stdio transport (Content-Length framing)
# ---------------------------------------------------------------------------

def read_message():
    """Read one MCP frame from stdin. Returns dict or None on EOF."""
    headers = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        key, _, value = line.decode("utf-8", "replace").partition(":")
        headers[key.strip().lower()] = value.strip()
    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None
    body = sys.stdin.buffer.read(length)
    return json.loads(body.decode("utf-8"))


def send_message(msg):
    body = json.dumps(msg).encode("utf-8")
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    sys.stdout.buffer.flush()


def result_response(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def error_response(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": code, "message": message}}


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

def handle_tools_call(params, client):
    name = params.get("name")
    args = params.get("arguments") or {}
    if name not in TOOL_TO_COMMAND:
        return {"content": [{"type": "text", "text": "unknown tool: %s" % name}],
                "isError": True}
    if name == "execute_blender_code" and SAFE_MODE:
        try:
            check_code_safe(args.get("code", ""))
        except UnsafeCodeError as exc:
            return {"content": [{"type": "text",
                                 "text": "safe mode blocked this script: %s" % exc}],
                    "isError": True}
    try:
        result = client.call(TOOL_TO_COMMAND[name], args)
    except BlenderNotReachable as exc:
        return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    except BlenderError as exc:
        return {"content": [{"type": "text", "text": "Blender error: %s" % exc}],
                "isError": True}
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}


def handle_message(msg, client):
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return result_response(req_id, {
            "protocolVersion": params.get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return result_response(req_id, {})
    if method == "tools/list":
        return result_response(req_id, {"tools": TOOLS})
    if method == "tools/call":
        return result_response(req_id, handle_tools_call(params, client))
    if method == "resources/list":
        return result_response(req_id, {"resources": []})
    if method == "prompts/list":
        return result_response(req_id, {"prompts": []})
    if req_id is not None:
        return error_response(req_id, -32601, "method not found: %s" % method)
    return None


def main():
    client = BlenderClient()
    while True:
        try:
            msg = read_message()
        except Exception as exc:  # noqa: BLE001 - a bad frame must not kill the server
            sys.stderr.write("mcp read error: %s\n" % exc)
            sys.stderr.flush()
            continue
        if msg is None:
            break
        try:
            reply = handle_message(msg, client)
        except Exception as exc:  # noqa: BLE001 - never crash on a tool call
            reply = error_response(msg.get("id"), -32603, "internal error: %s" % exc)
        if reply is not None:
            send_message(reply)


if __name__ == "__main__":
    main()
