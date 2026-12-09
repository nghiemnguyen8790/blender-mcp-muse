# Blender MCP for Muse

Control Blender from **Muse / Koda** over MCP: build scenes with code,
apply PBR materials, set up studio lighting, place cameras, render with
Eevee/Cycles, and look at the result — all from chat.

GitHub: https://github.com/nghiemnguyen8790/blender-mcp-muse

> House build, written from scratch (stdlib only, MIT). Inspired by the
> reel from Nguyễn Phước Vĩnh Hưng (15/10/2026) showing
> [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender)
> (GPL-3.0, ~37,900★) driving Blender from Gemini/Antigravity. That repo
> targets Claude/Gemini; this one is a small, auditable bridge built for
> Muse and for the house beauty checklist (3-point + rim light, PBR,
> 50mm/85mm camera, Eevee-first rendering). No code was copied from it.

## How it works

```
Muse ──(MCP over stdio)──> mcp_server.py ──(JSON over TCP localhost:9877)──> Blender addon
                                                                                 (bpy)
```

Two parts, both in this repo:

1. **`addon/blender_mcp_muse.py`** — a single-file Blender addon. Opens a
   TCP socket server on `127.0.0.1:9877` inside Blender and executes JSON
   commands (create, material, light, camera, render, save). N-panel
   "Muse MCP" with Start/Stop.
2. **`server/mcp_server.py`** — a stdio MCP server (JSON-RPC 2.0, Python
   standard library only, zero dependencies). Exposes 11 tools to Muse
   and forwards them to the addon. Safe mode is ON by default.

## Tools (11)

| Tool | What it does |
|---|---|
| `ping_blender` | Addon + Blender versions, object count |
| `get_scene_info` | Scene summary; drill into one object with `root` |
| `clear_scene` | Delete every object (fresh start; use first in a new scene) |
| `execute_blender_code` | Run `bpy` Python (safe-mode checked) |
| `create_primitive` | cube / sphere / cylinder / cone / torus / plane / monkey |
| `apply_pbr_material` | Principled BSDF: base color, metallic, roughness, subsurface |
| `setup_studio_lighting` | 3-point + rim (key 400W warm 45°, fill ~25%, rim 600W) |
| `setup_camera` | 50mm portrait / 85mm close-up, optional DOF |
| `render_image` | Eevee (default) or Cycles to PNG; AgX for Cycles |
| `look` | Quick Workbench screenshot for visual QA |
| `save_blend` | Save the `.blend` file |

## Quickstart

```bash
# 1. Install the addon in Blender:
#    Edit > Preferences > Add-ons > Install... > addon/blender_mcp_muse.py > enable it
#    Sidebar N > Muse MCP > Start Muse MCP Server

# 2. Point Muse at the server (see examples/muse-mcp-config.json):
{
  "mcpServers": {
    "blender-muse": {
      "command": "python3",
      "args": ["/absolute/path/to/blender-mcp-muse/server/mcp_server.py"],
      "env": {"BLENDER_MCP_MUSE_SAFE_MODE": "1"}
    }
  }
}

# 3. Ask Muse: "Is Blender connected? Show me the scene info."
```

Full guide: [docs/INSTALL.md](docs/INSTALL.md) (Windows + sandbox).
Example prompts: [examples/prompt-examples.md](examples/prompt-examples.md).

## Tests

```bash
python3 tests/test_server.py                                   # MCP smoke test, no Blender needed
blender -b --python tests/test_addon_headless.py -- /tmp/out/   # addon + Eevee render test
# live socket test (Blender server on :9877 + MCP over stdio): see the
# verification log in the skill (local-blender-mcp) — 12/13 PASS 09/12/2026
# (1 timeout: Eevee render via socket took >30s in the sandbox; the PNG
# itself rendered fine — use a 120s client timeout for renders).
```

Verified 09/12/2026 in the sandbox (Blender 4.5.0): MCP smoke test 16/16,
headless addon test 16/16 (incl. light-aim check + Eevee render, eye-checked:
single red cube, correct framing), live socket test 12/13 (see note above).

## Safety

- **Safe mode ON by default.** `execute_blender_code` is AST-checked:
  file I/O (`open`), subprocess/network (`os`, `sys`, `subprocess`,
  `socket`, `shutil`, `pathlib`, `urllib`, `requests`), `eval`/`exec`/
  `compile`/`__import__`/`input` are blocked. Normal Blender work is
  allowed. Disable only for code you wrote yourself
  (`BLENDER_MCP_MUSE_SAFE_MODE=0`).
- **Localhost only.** The addon socket has no authentication — it binds
  `127.0.0.1` by default. Never expose the port; never run it on a
  machine you don't trust. Don't open `.blend` files from unknown
  sources with the server running.
- **Save before big edits.** The server never modifies your files on its
  own, but an agent edit can. Keep a backup copy of any scene you care
  about.
- **Telemetry: none.** This bridge collects nothing and phones home nowhere.

## House rules baked in

- Beauty checklist from `local-blender-agent-skills` (3-point + rim,
  PBR with subsurface, 50mm/85mm, AgX, bevel/PBR discipline) is the
  default in `setup_studio_lighting` / `apply_pbr_material` /
  `setup_camera` — the agent doesn't have to remember the numbers.
- Eevee first. Cycles is available but slow: ~11.5 min/frame at 720p
  measured in the sandbox — Cycles belongs on the RTX 3060 machine.
- After every modeling/material change: `look`, look at the image, fix,
  repeat. No blind "done".

## License

MIT — see [LICENSE](LICENSE). Vietnamese guide: [README.vi.md](README.vi.md).
