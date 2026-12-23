"""AETHERIA final render helper: cameras, Cycles setup, render + brightness verification."""
import bpy, os, math, time
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

def _key_points():
    pts=[(-4+76*math.cos(2*math.pi*i/24),5+73*math.sin(2*math.pi*i/24),2.0) for i in range(24)]
    pts+=[(0,54,88),(0,12,72),(46,8,48),(-44,-3,44),(-4,5,-45)]
    return [Vector(q) for q in pts]
# (theta deg around island centre, distance, camera height)
CAMS={'DAY':('CAM_Day',-40,300,125),'SUNSET':('CAM_Sunset',-132,300,100),'NIGHT':('CAM_Night',-48,300,100)}

def fit_camera(mode,mx=0.07,my=0.08):
    sc=bpy.context.scene; name,th,R,z=CAMS[mode]; cam=bpy.data.objects[name]
    cam.location=(R*math.cos(math.radians(th)),12+R*math.sin(math.radians(th)),z)
    best=None; pts=_key_points()
    for tz in range(-5,45,5):
        cam.rotation_euler=(Vector((-4,10,tz))-cam.location).to_track_quat('-Z','Y').to_euler()
        for lens in range(60,14,-1):
            cam.data.lens=lens; bpy.context.view_layer.update(); ok=True
            for q in pts:
                v=world_to_camera_view(sc,cam,q)
                if not (mx<=v.x<=1-mx and my<=v.y<=1-my): ok=False;break
            if ok:
                if best is None or lens>best[0]: best=(lens,tz)
                break
    lens,tz=best; cam.data.lens=lens
    cam.rotation_euler=(Vector((-4,10,tz))-cam.location).to_track_quat('-Z','Y').to_euler(); bpy.context.view_layer.update()
    return cam

def setup_cycles(sc,samples,res_pct):
    sc.render.engine='CYCLES'; sc.render.resolution_x=1920; sc.render.resolution_y=1080; sc.render.resolution_percentage=res_pct
    c=sc.cycles; c.samples=samples; c.use_adaptive_sampling=True; c.adaptive_threshold=0.02
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'
    c.max_bounces=8; c.diffuse_bounces=3; c.glossy_bounces=3; c.transmission_bounces=6; c.volume_bounces=1; c.transparent_max_bounces=8
    c.volume_step_rate=2.0; c.volume_max_steps=64; c.sample_clamp_indirect=10.0
    try:
        p=bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX','CUDA'):
            p.compute_device_type=t; p.get_devices()
            if any(x.type==t for x in p.devices): break
        for x in p.devices: x.use=(x.type!='CPU')
        c.device='GPU'
    except Exception as e: print('GPU setup failed',e)
    sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_depth='16'
    sc.view_settings.view_transform='AgX'

def render_mode(mode,outpath,samples=128,res_pct=100):
    sc=bpy.context.scene
    getattr(bpy.ops.aetheria,mode.lower()+'_mode')()
    cam=fit_camera(mode); sc.camera=cam
    setup_cycles(sc,samples,res_pct); sc.render.filepath=outpath
    t=time.time(); bpy.ops.render.render(write_still=True); dt=time.time()-t
    return dict(mode=mode,seconds=round(dt,1),lens=cam.data.lens,path=outpath)

def analyse(path):
    import numpy as np
    im=bpy.data.images.load(path,check_existing=False); im.reload()
    W,H=im.size; a=np.array(im.pixels[:],dtype=np.float32).reshape(H,W,4)[:,:,:3]
    lum=a[:,:,0]*0.2126+a[:,:,1]*0.7152+a[:,:,2]*0.0722
    r=dict(size=(W,H),mean=round(float(lum.mean()),3),p1=round(float(np.percentile(lum,1)),3),p99=round(float(np.percentile(lum,99)),3),
           black=round(float((lum<0.01).mean()),4),white=round(float((lum>0.98).mean()),4),
           centre_mean=round(float(lum[H//4:3*H//4,W//4:3*W//4].mean()),3),nan=bool(np.isnan(a).any()))
    # coarse 16x9 luminance map (top row first) for composition sanity
    g=lum.reshape(9,H//9,16,W//16).mean(axis=(1,3))[::-1]
    r['grid']=[[round(float(v),2) for v in row] for row in g]
    bpy.data.images.remove(im)
    return r
