# Example prompts — what to ask Muse once Blender is connected
# (Blender open, addon enabled, server started, MCP configured).
#
# Work in small steps. After every modeling/material step, ask Muse to
# `look` and actually look at the screenshot before continuing.
# Never ask for a full film in one call — one scene, then render, then QA.

## 1. First connection check
> Is Blender connected? Show me the scene info.

## 2. Studio portrait (beauty checklist test)
> Create a 50mm camera at [4, -6, 3] looking at [0, 0, 1].
> Add a red cube at [0, 0, 1], PBR material, roughness 0.5, subsurface 0.2.
> Set up studio lighting (3-point + rim) and render a 1280x720 Eevee image
> to /tmp/studio-test.png, then look at it and tell me what is wrong.

## 3. Blocky character (house style — Roblox blocky, film law 05/12/2026)
> Build a blocky character from cubes: head 0.5m, torso, arms, legs,
> blue robe, bevel is not available via MCP — use PBR roughness 0.6 and
> a catchlight: add two small white cubes on the eyes.
> Set up studio lighting, 50mm camera, render Eevee 1280x720 and show me
> the screenshot. Face must be fully visible, nothing covering it.

## 4. Snow mountain backdrop (Thien Son style)
> Create a wide snowy mountain range: 5 cones, wide bases (h/r 0.6),
> different heights, white PBR roughness 0.9. Ground plane white.
> Studio lighting, camera 50mm at [8, -12, 4], render Eevee 1920x1080.

## 5. Fix pass (the loop that makes things beautiful)
> Look at the render. The mountains read as flag poles — make the bases
> wider and overlap them. Re-render and show me the new screenshot.

## 6. Save
> Save the .blend to /home/user/blender-mcp-muse/examples/studio.blend
