# Install — Blender MCP for Muse

## Requirements
- Blender 3.0 or newer (developed + tested on **Blender 4.5.0**)
- Python 3.10 or newer (for the MCP server; the addon runs on Blender's
  own Python, no install needed there)
- No other dependencies — the server is standard library only.

## Windows (Nghiêm's main machine, RTX 3060)

1. Install Blender 4.5.0+ (or 5.3 LTS to match the house Blender skills).
   https://www.blender.org/download/
2. Install Python 3.11+ from https://www.python.org/downloads/
   (tick "Add python.exe to PATH").
3. Copy this repo somewhere stable, e.g. `C:\tools\blender-mcp-muse\`.
4. Install the addon in Blender:
   - Open Blender → Edit → Preferences → Add-ons → Install…
   - Pick `addon/blender_mcp_muse.py` → enable **Interface: Muse MCP for Blender**.
   - In the 3D viewport press `N` → tab **Muse MCP** → **Start Muse MCP Server**
     (it also autostarts when Blender opens, if enabled in preferences).
5. Point Muse at the server — add to your Muse MCP config:
   ```json
   {
     "mcpServers": {
       "blender-muse": {
         "command": "python",
         "args": ["C:\\tools\\blender-mcp-muse\\server\\mcp_server.py"],
         "env": {"BLENDER_MCP_MUSE_SAFE_MODE": "1"}
       }
     }
   }
   ```
   Use the absolute path to your copy. Restart Muse after editing the config.
6. Test: in Muse, ask "Is Blender connected? Show me the scene info."
   If Blender is open with the addon server running, you get versions +
   object count. If not, the error tells you exactly what to start.

## Sandbox / Linux (headless test only)

```bash
# 1. Addon test (no MCP client needed):
blender -b --python tests/test_addon_headless.py -- /tmp/mcp-muse-test/
#    -> result.json + look.png + eevee-test.png in /tmp/mcp-muse-test/

# 2. MCP server smoke test (no Blender needed):
python3 tests/test_server.py

# 3. Live socket test (Blender stays up as the server):
nohup blender -b --python tests/run_addon_server.py -- /tmp/mcp-muse-test/ 9877 \
  > /tmp/mcp-muse-blender.log 2>&1 &
python3 tests/test_server.py   # ping_blender now answers instead of erroring
kill %1  # stop Blender when done
```

Sandbox limits (honest):
- System `python3` in an exec session **cannot write files** (sandbox
  EPERM quirk) — the MCP server never writes files, so it is fine.
- Blender's own Python **can** write (renders, .blend saves) — the addon
  works headless in the sandbox.
- **Do not run heavy Cycles renders in the sandbox** — Cycles 720p measured
  ~11.5 min/frame there. Eevee only in the sandbox; Cycles belongs on the
  RTX 3060 machine.
- The sandbox has no GUI, so the N-panel buttons can't be clicked — use
  the headless scripts above.

## Safe mode (default ON)
`execute_blender_code` is AST-checked before it reaches Blender. Blocked:
file I/O (`open`), subprocess/network (`os`, `sys`, `subprocess`,
`socket`, `shutil`, `pathlib`, `urllib`, `requests`), `eval`/`exec`/
`compile`/`__import__`/`input`. Normal Blender work (modeling, materials,
lights, camera, render, save) is allowed. Turn it off only for code you
wrote yourself: `BLENDER_MCP_MUSE_SAFE_MODE=0`.

## Troubleshooting
| Problem | Fix |
|---|---|
| `cannot reach Blender addon at 127.0.0.1:9877` | Open Blender, enable the addon, Sidebar N > Muse MCP > Start. |
| `spawn python3 ENOENT` / server won't start in Muse | Use the absolute python path in the MCP config. |
| First command fails, then it works | Normal — retry once; the socket needs a warm-up call. |
| Addon not listed in Preferences | Click Install… and pick `addon/blender_mcp_muse.py`, or restart Blender. |
| Port 9877 busy | Set another port in addon preferences and in `BLENDER_MCP_MUSE_PORT`. |
| Cycles render is extremely slow | Expected in the sandbox / on CPU. Use Eevee there; Cycles on RTX 3060. |
