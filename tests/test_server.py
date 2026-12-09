#!/usr/bin/env python3
"""Smoke test for the MCP server — no Blender needed.

Spawns server/mcp_server.py over stdio and checks:
  1. initialize handshake
  2. tools/list returns the 10 house tools
  3. ping
  4. tools/call ping_blender with no Blender running -> clean error, no crash
  5. tools/call execute_blender_code with unsafe code -> safe-mode rejection
  6. tools/call with an unknown tool -> clean error

Run:  python3 tests/test_server.py
Exit code 0 = all checks pass.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server", "mcp_server.py")


def send(proc, msg):
    body = json.dumps(msg).encode("utf-8")
    proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    proc.stdin.flush()


def recv(proc):
    headers = {}
    while True:
        line = proc.stdout.readline()
        if not line:
            raise EOFError("server closed stdout")
        line = line.strip()
        if not line:
            break
        key, _, value = line.decode("utf-8", "replace").partition(":")
        headers[key.strip().lower()] = value.strip()
    length = int(headers.get("content-length", "0"))
    body = proc.stdout.read(length)
    return json.loads(body.decode("utf-8"))


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" — " + detail) if detail else ""))
    return cond


def main():
    env = dict(os.environ)
    env["BLENDER_MCP_MUSE_PORT"] = "9877"  # nothing listens here in this test
    env["BLENDER_MCP_MUSE_SAFE_MODE"] = "1"
    proc = subprocess.Popen(
        [sys.executable, SERVER],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env,
    )
    ok = True
    try:
        send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2024-11-05",
                               "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}})
        r = recv(proc)
        ok &= check("initialize handshake",
                    r.get("result", {}).get("serverInfo", {}).get("name") == "blender-mcp-muse",
                    str(r.get("result", {}).get("serverInfo")))
        send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        r = recv(proc)
        tools = r.get("result", {}).get("tools", [])
        names = [t["name"] for t in tools]
        ok &= check("tools/list returns 11 tools", len(tools) == 11, ", ".join(names))
        for want in ("ping_blender", "get_scene_info", "clear_scene", "execute_blender_code",
                     "create_primitive", "apply_pbr_material", "setup_studio_lighting",
                     "setup_camera", "render_image", "look", "save_blend"):
            ok &= check("tool present: " + want, want in names)
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "ping"})
        r = recv(proc)
        ok &= check("ping", r.get("result") == {})
        send(proc, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                    "params": {"name": "ping_blender", "arguments": {}}})
        r = recv(proc)
        text = r.get("result", {}).get("content", [{}])[0].get("text", "")
        ok &= check("ping_blender without Blender -> clean error, no crash",
                    r.get("result", {}).get("isError") is True and "cannot reach Blender" in text, text[:120])
        send(proc, {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                    "params": {"name": "execute_blender_code",
                               "arguments": {"code": "import os\nos.system('id')"}}})
        r = recv(proc)
        text = r.get("result", {}).get("content", [{}])[0].get("text", "")
        ok &= check("safe mode blocks os.system", "safe mode blocked" in text, text[:120])
        send(proc, {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
                    "params": {"name": "execute_blender_code",
                               "arguments": {"code": "open('/tmp/x','w')"}}})
        r = recv(proc)
        text = r.get("result", {}).get("content", [{}])[0].get("text", "")
        ok &= check("safe mode blocks open()", "safe mode blocked" in text, text[:120])
        send(proc, {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                    "params": {"name": "no_such_tool", "arguments": {}}})
        r = recv(proc)
        ok &= check("unknown tool -> clean error",
                    r.get("result", {}).get("isError") is True)
    finally:
        proc.stdin.close()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
