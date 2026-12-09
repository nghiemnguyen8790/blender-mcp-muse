# Studio scene via execute_blender_code — paste into Muse, or run in Blender.
# Builds: red cube hero + studio lighting + 50mm camera, then renders.
# This is the same scene the headless test builds (tests/test_addon_headless.py).

import bpy

# Clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Hero cube (blocky, house style)
bpy.ops.mesh.primitive_cube_add(location=(0, 0, 1))
cube = bpy.context.active_object
cube.name = "MuseCube"
mat = bpy.data.materials.new(name="MuseRed")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.8, 0.2, 0.2, 1.0)
bsdf.inputs["Roughness"].default_value = 0.5
bsdf.inputs["Subsurface Weight"].default_value = 0.2
cube.data.materials.append(mat)

# 3-point + rim (house beauty checklist)
def area_light(name, loc, rot, energy, size, color):
    data = bpy.data.lights.new(name=name, type="AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    return obj

area_light("Key", (2.5, -2.5, 3.5), (0.9, 0.0, 0.7), 1000, 2.5, (1.0, 0.9, 0.75))
area_light("Fill", (-2.5, -1.5, 2.0), (0.9, 0.0, -0.7), 280, 2.0, (0.9, 0.95, 1.0))
area_light("Rim", (0.5, 3.0, 3.0), (1.2, 0.0, 2.6), 1500, 1.5, (1.0, 0.95, 0.85))

# 50mm camera
cam_data = bpy.data.cameras.new("MuseCamera")
cam_data.lens = 50
cam = bpy.data.objects.new("MuseCamera", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (4, -6, 3)
import mathutils
direction = mathutils.Vector((0, 0, 1)) - mathutils.Vector((4, -6, 3))
cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = cam

# Eevee render
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.filepath = "/tmp/muse-studio.png"
bpy.ops.render.render(write_still=True)
print("rendered /tmp/muse-studio.png")
