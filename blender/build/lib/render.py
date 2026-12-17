"""Lighting, cameras and Cycles render helpers."""
VIEW_TRANSFORM = __import__('os').environ.get('VIEW_TRANSFORM', 'Khronos PBR Neutral')
import bpy, math, os
from mathutils import Vector

def setup_world(strength=1.0, sun_elev=38, sun_az=300, lamp=False, sun=0.4, exposure=-2.0):
    """Physical sky (multiple scattering) with its sun disc; az measured from +Y towards +X."""
    w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
    bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = math.radians(sun_elev)
    # sky sun_rotation: angle around Z from +Y? (Blender: 0 = sun towards +Y... we measure from +Y to +X)
    sky.sun_rotation = math.radians(-sun_az) % (2 * math.pi)
    sky.altitude = 50; sky.sun_disc = True; sky.sun_intensity = sun; sky.sun_size = math.radians(0.545)
    bg = nt.nodes.new('ShaderNodeBackground'); bg.inputs[1].default_value = strength
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(sky.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], out.inputs[0])
    sc = bpy.context.scene
    sc.view_settings.exposure = exposure
    return sky

def camera(name, loc, target, lens=28, ortho=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_end = 500
    if ortho: cd.type = 'ORTHO'; cd.ortho_scale = ortho
    co = bpy.data.objects.new(name, cd); bpy.context.scene.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return co

def pano_camera(name, loc, heading_deg=0.0):
    cd = bpy.data.cameras.new(name); cd.type = 'PANO'
    try: cd.panorama_type = 'EQUIRECTANGULAR'
    except Exception: cd.cycles.panorama_type = 'EQUIRECTANGULAR'
    co = bpy.data.objects.new(name, cd); bpy.context.scene.collection.objects.link(co)
    co.location = loc; co.rotation_euler = (math.radians(90), 0, math.radians(heading_deg))
    return co

def render(cam, path, res=960, aspect=0.66, samples=32, engine='CYCLES', exposure=None):
    sc = bpy.context.scene; sc.camera = cam
    if exposure is not None: sc.view_settings.exposure = exposure
    sc.render.engine = engine
    if engine == 'CYCLES':
        sc.cycles.device = 'CPU'; sc.cycles.samples = samples; sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 6
    sc.render.resolution_x = res; sc.render.resolution_y = int(res * aspect)
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = VIEW_TRANSFORM
    if VIEW_TRANSFORM == 'AgX': sc.view_settings.look = 'AgX - Punchy'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
