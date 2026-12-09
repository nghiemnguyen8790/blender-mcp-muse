"""Blender MCP client — talks to the Blender addon over TCP (localhost).

One connection per call, newline-delimited JSON. Retries once on a stale
connection. Raises BlenderNotReachable when Blender (or the addon server)
is not running, so the MCP layer can return a clear, actionable error.
"""

import json
import os
import socket

DEFAULT_HOST = os.environ.get("BLENDER_MCP_MUSE_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("BLENDER_MCP_MUSE_PORT", "9877"))
DEFAULT_TIMEOUT = float(os.environ.get("BLENDER_MCP_MUSE_TIMEOUT", "120"))


class BlenderNotReachable(Exception):
    pass


class BlenderError(Exception):
    pass


class BlenderClient:
    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT, timeout=DEFAULT_TIMEOUT):
        self.host = host
        self.port = port
        self.timeout = timeout

    def call(self, command, params=None, request_id="1"):
        """Send one command, return the addon's result dict.

        Raises BlenderNotReachable (nothing listening) or BlenderError
        (the addon answered with status=error).
        """
        payload = json.dumps({"type": command, "params": params or {}, "id": request_id}) + "\n"
        last_error = None
        for _attempt in range(2):
            try:
                with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
                    sock.settimeout(self.timeout)
                    sock.sendall(payload.encode("utf-8"))
                    buf = b""
                    while b"\n" not in buf:
                        chunk = sock.recv(65536)
                        if not chunk:
                            break
                        buf += chunk
                    if not buf:
                        raise BlenderError("empty reply from Blender addon")
                    reply = json.loads(buf.split(b"\n", 1)[0].decode("utf-8"))
            except (ConnectionRefusedError, socket.timeout, OSError) as exc:
                last_error = exc
                continue
            if reply.get("status") != "ok":
                raise BlenderError(reply.get("error", "unknown addon error"))
            return reply.get("result")
        raise BlenderNotReachable(
            "cannot reach Blender addon at %s:%s (%s). "
            "Open Blender, enable 'Muse MCP for Blender' and start its server "
            "(Sidebar N > Muse MCP > Start Muse MCP Server)." % (self.host, self.port, last_error)
        )
