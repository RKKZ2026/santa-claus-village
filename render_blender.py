import bpy, math, sys
from pathlib import Path
from mathutils import Vector
P=Path(__file__).resolve().parent
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(P/'village.glb'))
scene=bpy.context.scene
# Ground only for visualisation (not added to GIS model).
bpy.ops.mesh.primitive_plane_add(size=1600,location=(0,0,-.09))
ground=bpy.context.object;ground.name='Preview snow — NOT in GIS GLB'
mat=bpy.data.materials.new('Preview snow');mat.diffuse_color=(.83,.9,.96,1);mat.use_nodes=True
bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.85,.9,.95,1);bs.inputs['Roughness'].default_value=.92;ground.data.materials.append(mat)
world=bpy.data.worlds.new('Winter sky');scene.world=world;world.use_nodes=True
bg=world.node_tree.nodes['Background'];bg.inputs[0].default_value=(.66,.78,1,1);bg.inputs[1].default_value=.55
bpy.ops.object.light_add(type='SUN',location=(-100,-100,150));sun=bpy.context.object;sun.data.energy=2.2;sun.data.angle=math.radians(9);sun.data.color=(1,.88,.73);sun.rotation_euler=(math.radians(33),math.radians(-32),math.radians(-28))
# Soft fill from front, broad enough for light window trim on facade.
bpy.ops.object.light_add(type='AREA',location=(-70,75,95));light=bpy.context.object;light.data.energy=2500;light.data.shape='DISK';light.data.size=70;light.rotation_euler=(Vector((0,-20,5))-light.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.clip_end=3000
scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=False;scene.cycles.device='CPU'
scene.render.resolution_x=1400;scene.render.resolution_y=950;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
scene.render.threads_mode='FIXED';scene.render.threads=6
def render(name,target,offset,scale,rx=1400,ry=950):
 cam.location=Vector(target)+Vector(offset);cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
 scene.render.resolution_x=rx;scene.render.resolution_y=ry
 scene.render.filepath=str(P/name);bpy.ops.render.render(write_still=True)
choices=set(sys.argv[sys.argv.index('--')+1:]) if '--' in sys.argv else {'office','hotel','village'}
if 'office' in choices:render('office-preview.png',(8,-30,10),(-75,90,30),86)
if 'hotel' in choices:render('reception-preview.png',(-120,-66,8),(95,-40,25),63)
if 'hotel-side' in choices:render('reception-side-preview.png',(-120,-66,8),(65,80,30),62)
if 'cabins' in choices:render('cottages-preview.png',(-393,-190,3),(35,75,30),53)
if 'village' in choices:render('village-preview.png',(-35,-60,0),(-720,650,900),1450,1500,1000)
