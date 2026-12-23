bl_info = {"name": "AETHERIA Control Center", "author": "AETHERIA project", "version": (1, 0, 0),
           "blender": (5, 0, 0), "location": "3D Viewport > N-panel > AETHERIA CONTROL CENTER",
           "description": "Day / Sunset / Night lighting presets for the AETHERIA scene", "category": "Lighting"}
import bpy, math, os
from mathutils import Vector

# ---------------------------------------------------------------- presets
HDRI = {'DAY': 'kloofendal_48d_partly_cloudy_puresky_2k.hdr',
        'SUNSET': 'qwantani_sunset_puresky_2k.hdr',
        'NIGHT': 'qwantani_moonrise_puresky_2k.hdr'}
# direction of the sun / moon baked into each HDRI (azimuth/elevation in degrees, measured from the files)
HDRI_SUN_AZ = {'DAY': 145.8, 'SUNSET': 144.1, 'NIGHT': 144.1}

PRESETS = {
 'DAY': dict(world_strength=1.25, world_clamp=6.0, sky_sat=1.55, sun_az=-115.0, sun_elev=46.0, sun_energy=6.5, sun_color=(1.0, 0.93, 0.82), sun_angle=0.6,
             fill_energy=90.0, fill_color=(0.62, 0.78, 1.0), spot=0.0, pt_sun=0.0, pt_forest=0.0, pt_moon=0.0, pt_tree=0.0,
             fog=0.0002, fog_color=(0.7, 0.84, 1.0), exposure=0.1, glare=0.0, glare_thr=1.5, fx_night=False,
             leaf_glow=0.0, emit=0),
 'SUNSET': dict(world_strength=0.42, world_clamp=6.0, sky_sat=1.35, sun_az=-150.0, sun_elev=6.5, sun_energy=5.0, sun_color=(1.0, 0.45, 0.14), sun_angle=1.0,
             fill_energy=120.0, fill_color=(0.78, 0.5, 0.85), spot=0.0, pt_sun=3000.0, pt_forest=2500.0, pt_moon=3000.0, pt_tree=1500.0,
             fog=0.0004, fog_color=(1.0, 0.5, 0.3), exposure=-0.05, glare=0.25, glare_thr=1.2, fx_night=False,
             leaf_glow=0.3, emit=1),
 'NIGHT': dict(world_strength=0.13, world_clamp=4.0, sky_sat=1.3, sun_az=-120.0, sun_elev=34.0, sun_energy=0.9, sun_color=(0.55, 0.66, 1.0), sun_angle=1.5,
             fill_energy=75.0, fill_color=(0.25, 0.35, 0.95), spot=45000.0, pt_sun=9000.0, pt_forest=7000.0, pt_moon=9000.0, pt_tree=9000.0,
             fog=0.0014, fog_color=(0.35, 0.45, 0.95), exposure=0.7, glare=0.65, glare_thr=0.8, fx_night=True,
             leaf_glow=2.2, emit=2),
}
# emission strengths per material: (day, sunset, night)
EMIT = {'M_WindowWarm': (0.6, 3.5, 7.0), 'M_WindowCool': (0.5, 1.8, 7.0), 'M_WindowForest': (0.5, 2.5, 6.0),
        'M_Lantern': (0.8, 6.0, 14.0), 'M_ForestGlow': (1.5, 3.5, 10.0), 'M_MoonGlow': (1.5, 3.5, 12.0),
        'M_Orb': (2.0, 6.0, 18.0), 'M_TreeGlow': (1.5, 3.5, 10.0), 'M_Firefly': (0.0, 0.0, 30.0),
        'M_Crystal': (0.1, 0.9, 4.0), 'M_CrystalBlue': (0.1, 0.9, 4.0), 'M_Waterfall': (0.15, 0.15, 0.5)}

LIGHT_SPECS = [  # name, type, location
 ('LIGHT_Sun', 'SUN', (0, 0, 120)),
 ('LIGHT_SkyFill_Area', 'AREA', (0, 12, 150)),
 ('LIGHT_Spot_MoonFortress', 'SPOT', (0, 4, 62)),
 ('LIGHT_Point_SunCitadel', 'POINT', (-34, -3, 26)),
 ('LIGHT_Point_ForestKeep', 'POINT', (38, 6, 14)),
 ('LIGHT_Point_MoonFortress', 'POINT', (0, 40, 24)),
 ('LIGHT_Point_Tree', 'POINT', (0, 12, 32)),
]

def _hdri_path(name):
    cands = [bpy.path.abspath('//hdri/' + name),
             os.path.join(os.path.expanduser('~'), 'Documents', 'AETHERIA_Project', 'hdri', name)]
    for c in cands:
        if os.path.exists(c): return c
    return None

def _collection(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c

def ensure_rig(scene):
    col = _collection('LIGHTS')
    for name, typ, loc in LIGHT_SPECS:
        ob = bpy.data.objects.get(name)
        if ob is None:
            ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, typ)
            ob = bpy.data.objects.new(name, ld); col.objects.link(ob); ob.location = loc
        elif ob.name not in col.objects:
            col.objects.link(ob)
    # sun lamp may have been created earlier in another collection: move it into LIGHTS, keep a single copy
    sun = bpy.data.objects['LIGHT_Sun']
    for c in list(sun.users_collection):
        if c != col: c.objects.unlink(sun)
    if sun.name not in col.objects: col.objects.link(sun)
    a = bpy.data.objects['LIGHT_SkyFill_Area'].data; a.shape = 'RECTANGLE'; a.size = 260; a.size_y = 260
    s = bpy.data.objects['LIGHT_Spot_MoonFortress']; s.data.spot_size = math.radians(42); s.data.spot_blend = 0.6; s.data.shadow_soft_size = 2.0
    s.rotation_euler = (Vector((0, 54, 38)) - s.location).to_track_quat('-Z', 'Y').to_euler()
    f = bpy.data.objects['LIGHT_SkyFill_Area']; f.rotation_euler = (0, 0, 0)
    for n, col_, r in (('LIGHT_Point_SunCitadel', (1.0, 0.7, 0.35), 3.0), ('LIGHT_Point_ForestKeep', (0.35, 1.0, 0.5), 3.0),
                       ('LIGHT_Point_MoonFortress', (0.5, 0.7, 1.0), 3.0), ('LIGHT_Point_Tree', (0.3, 1.0, 0.8), 4.0)):
        l = bpy.data.objects[n].data; l.color = col_; l.shadow_soft_size = r

def ensure_world(scene):
    w = bpy.data.worlds.get('AETHERIA_World') or bpy.data.worlds.new('AETHERIA_World')
    w.use_nodes = True; scene.world = w; nt = w.node_tree
    if nt.nodes.get('AETH_ENV') is None:
        nt.nodes.clear()
        tc = nt.nodes.new('ShaderNodeTexCoord'); tc.name = 'AETH_TC'
        mp = nt.nodes.new('ShaderNodeMapping'); mp.name = 'AETH_MAP'
        env = nt.nodes.new('ShaderNodeTexEnvironment'); env.name = 'AETH_ENV'
        clamp = nt.nodes.new('ShaderNodeVectorMath'); clamp.name = 'AETH_CLAMP'; clamp.operation = 'MINIMUM'
        bg = nt.nodes.new('ShaderNodeBackground'); bg.name = 'AETH_BG'
        out = nt.nodes.new('ShaderNodeOutputWorld'); out.name = 'AETH_OUT'
        L = nt.links
        L.new(tc.outputs['Generated'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], env.inputs['Vector'])
        L.new(env.outputs['Color'], clamp.inputs[0]); L.new(clamp.outputs[0], bg.inputs['Color'])
        L.new(bg.outputs['Background'], out.inputs['Surface'])
        for i, (x, y) in enumerate(((-900, 0), (-700, 0), (-480, 0), (-260, 60), (-60, 0), (-60, -260), (160, 0))):
            pass
    if nt.nodes.get('AETH_SAT') is None:   # sky saturation control between HDRI clamp and Background
        sat = nt.nodes.new('ShaderNodeHueSaturation'); sat.name = 'AETH_SAT'
        nt.links.new(nt.nodes['AETH_CLAMP'].outputs[0], sat.inputs['Color']); nt.links.new(sat.outputs['Color'], nt.nodes['AETH_BG'].inputs['Color'])
    if nt.nodes.get('AETH_FOG'):      # an infinite world volume absorbs all sun/sky light -> never use one
        nt.nodes.remove(nt.nodes['AETH_FOG'])
    return w

def ensure_fog(scene):
    """Bounded atmosphere box (finite volume) - safe for Cycles, unlike a world volume."""
    m = bpy.data.materials.get('M_AtmosphereFog')
    if m is None:
        m = bpy.data.materials.new('M_AtmosphereFog'); m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        sc_ = nt.nodes.new('ShaderNodeVolumeScatter'); sc_.name = 'AETH_FOG'; sc_.inputs['Anisotropy'].default_value = 0.35
        out = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(sc_.outputs['Volume'], out.inputs['Volume'])
    ob = bpy.data.objects.get('FX_Atmosphere')
    if ob is None:
        me = bpy.data.meshes.new('FX_Atmosphere'); import bmesh
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
        me.materials.append(m)
        ob = bpy.data.objects.new('FX_Atmosphere', me)
        ob.location = (0, 12, -20); ob.scale = (400, 400, 240)
        ob.visible_shadow = False; ob.display_type = 'WIRE'
        _collection('FX_ATMOSPHERE').objects.link(ob)
    return m.node_tree.nodes['AETH_FOG']

def ensure_compositor(scene):
    ng = bpy.data.node_groups.get('AETHERIA_Compositor')
    if ng is None:
        ng = bpy.data.node_groups.new('AETHERIA_Compositor', 'CompositorNodeTree')
        ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl = ng.nodes.new('CompositorNodeRLayers'); rl.name = 'AETH_RL'
        gl = ng.nodes.new('CompositorNodeGlare'); gl.name = 'AETH_GLARE'
        go = ng.nodes.new('NodeGroupOutput'); go.name = 'AETH_OUT'
        rl.location = (-300, 0); gl.location = (0, 0); go.location = (300, 0)
        ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], go.inputs['Image'])
        try: gl.inputs['Type'].default_value = 'Fog Glow'
        except Exception: pass
        try: gl.inputs['Size'].default_value = 0.6
        except Exception: pass
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    return ng

def _set_emission(mat_name, value):
    m = bpy.data.materials.get(mat_name)
    if not m or not m.node_tree: return
    for n in m.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            sock = n.inputs['Emission Strength']
            if not sock.is_linked:
                sock.default_value = value
            else:   # emission driven by a Map Range (crystals): scale its output range relative to the original look
                src = sock.links[0].from_node
                if src.type == 'MAP_RANGE':
                    if 'aeth_base' not in m: m['aeth_base'] = (src.inputs['To Min'].default_value, src.inputs['To Max'].default_value)
                    k = value / 0.9 if value > 0 else 1.0
                    k = {0.1: 1.0, 0.9: 1.6, 4.0: 3.5}.get(value, k)
                    src.inputs['To Min'].default_value = m['aeth_base'][0] * k
                    src.inputs['To Max'].default_value = m['aeth_base'][1] * k

def _aim_sun(ob, az_deg, elev_deg):
    az, el = math.radians(az_deg), math.radians(elev_deg)
    to_sun = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
    ob.rotation_euler = to_sun.to_track_quat('Z', 'Y').to_euler()   # +Z points toward the sun, light travels along -Z

def apply_mode(scene, mode):
    P = PRESETS[mode]
    ensure_rig(scene); w = ensure_world(scene); ensure_compositor(scene)
    nt = w.node_tree
    # World: real HDRI + rotation so the baked sun/moon sits at the lamp direction
    path = _hdri_path(HDRI[mode]); env = nt.nodes['AETH_ENV']
    if path:
        env.image = bpy.data.images.load(path, check_existing=True)
    nt.nodes['AETH_MAP'].inputs['Rotation'].default_value[2] = math.radians(HDRI_SUN_AZ[mode] - P['sun_az'])
    nt.nodes['AETH_BG'].inputs['Strength'].default_value = P['world_strength']
    nt.nodes['AETH_SAT'].inputs['Saturation'].default_value = P['sky_sat']
    c = P['world_clamp']; nt.nodes['AETH_CLAMP'].inputs[1].default_value = (c, c, c)
    fog = ensure_fog(scene); fog.inputs['Density'].default_value = P['fog']; fog.inputs['Color'].default_value = (*P['fog_color'], 1)
    # lights (all persistent objects, only values change -> no duplicates)
    ob = bpy.data.objects
    sun = ob['LIGHT_Sun']; sun.data.energy = P['sun_energy']; sun.data.color = P['sun_color']; sun.data.angle = math.radians(P['sun_angle'])
    _aim_sun(sun, P['sun_az'], P['sun_elev'])
    fa = ob['LIGHT_SkyFill_Area']; fa.data.energy = P['fill_energy']; fa.data.color = P['fill_color']
    ob['LIGHT_Spot_MoonFortress'].data.energy = P['spot']; ob['LIGHT_Spot_MoonFortress'].data.color = (0.6, 0.75, 1.0)
    ob['LIGHT_Point_SunCitadel'].data.energy = P['pt_sun']; ob['LIGHT_Point_ForestKeep'].data.energy = P['pt_forest']
    ob['LIGHT_Point_MoonFortress'].data.energy = P['pt_moon']; ob['LIGHT_Point_Tree'].data.energy = P['pt_tree']
    # emissive materials
    idx = {'DAY': 0, 'SUNSET': 1, 'NIGHT': 2}[mode]
    for mn, vals in EMIT.items(): _set_emission(mn, vals[idx])
    lv = bpy.data.materials.get('M_TreeLeaves')
    if lv:
        for n in lv.node_tree.nodes:
            if n.type == 'MATH': n.inputs[1].default_value = P['leaf_glow']
    # effects: night fireflies, compositor glare, exposure
    fx = bpy.data.collections.get('FX_NIGHT')
    if fx: fx.hide_render = not P['fx_night']; fx.hide_viewport = not P['fx_night']
    g = scene.compositing_node_group.nodes['AETH_GLARE']
    try:
        g.inputs['Strength'].default_value = P['glare']; g.inputs['Threshold'].default_value = P['glare_thr']
        g.mute = P['glare'] <= 0.0
    except Exception: pass
    scene.view_settings.exposure = P['exposure']
    scene['aetheria_mode'] = mode
    return mode

# ---------------------------------------------------------------- UI
class _ModeOp:
    bl_options = {'REGISTER', 'UNDO'}
    mode = 'DAY'
    def execute(self, context):
        apply_mode(context.scene, self.mode)
        self.report({'INFO'}, 'AETHERIA: %s MODE applied' % self.mode)
        return {'FINISHED'}

class AETHERIA_OT_day_mode(_ModeOp, bpy.types.Operator):
    bl_idname = 'aetheria.day_mode'; bl_label = 'DAY MODE'; bl_description = 'Bright daylight: sun, blue sky HDRI, no glow'; mode = 'DAY'
class AETHERIA_OT_sunset_mode(_ModeOp, bpy.types.Operator):
    bl_idname = 'aetheria.sunset_mode'; bl_label = 'SUNSET MODE'; bl_description = 'Golden hour: low warm sun, sunset HDRI, warm glow'; mode = 'SUNSET'
class AETHERIA_OT_night_mode(_ModeOp, bpy.types.Operator):
    bl_idname = 'aetheria.night_mode'; bl_label = 'NIGHT MODE'; bl_description = 'Fantasy night: moon, glowing windows/crystals/tree, fireflies, bloom'; mode = 'NIGHT'

class AETHERIA_PT_control_center(bpy.types.Panel):
    bl_label = 'AETHERIA CONTROL CENTER'
    bl_idname = 'AETHERIA_PT_control_center'
    bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'AETHERIA CONTROL CENTER'
    def draw(self, context):
        col = self.layout.column(align=True)
        col.scale_y = 1.8
        col.operator('aetheria.day_mode', icon='LIGHT_SUN')
        col.operator('aetheria.sunset_mode', icon='LIGHT_HEMI')
        col.operator('aetheria.night_mode', icon='LIGHT_POINT')

CLASSES = (AETHERIA_OT_day_mode, AETHERIA_OT_sunset_mode, AETHERIA_OT_night_mode, AETHERIA_PT_control_center)

def register():
    for c in CLASSES:
        try: bpy.utils.unregister_class(c)
        except Exception: pass
        bpy.utils.register_class(c)

def unregister():
    for c in reversed(CLASSES):
        try: bpy.utils.unregister_class(c)
        except Exception: pass

if __name__ == '__main__':
    register()
