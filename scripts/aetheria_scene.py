"""
AETHERIA - THE THREE KINGDOMS ABOVE THE CLOUDS
==============================================
Scene-generation script for Blender 5.x (developed and tested on Blender 5.3.0).

Builds the complete floating-island environment procedurally (no external models):
  materials -> terrain -> water -> castles -> magical tree -> vegetation ->
  waterfalls -> floating rocks / crystals -> atmosphere -> lighting -> cameras -> render settings.

USAGE
  * From Blender's Text editor: open this file and press "Run Script" (builds everything).
  * Or:  import aetheria_scene; aetheria_scene.build_all()
  * Every stage is idempotent: re-running only rebuilds project-owned data (objects/collections/
    materials tagged with the custom property 'aetheria_owned'); unrelated data is never touched.

Lighting presets (DAY / SUNSET / NIGHT) are applied by aetheria_lighting_ui.py.
"""
import bpy, bmesh, math, random, os
from math import pi, sin, cos, atan2, sqrt, radians, floor, hypot, exp
from mathutils import Vector, Matrix, Euler, noise

SEED = 7
TAG = "aetheria_owned"
OWNED_COLLECTIONS = [
    "TERRAIN", "WATER", "BRIDGES_PATHS", "CASTLE_SUN", "CASTLE_FOREST", "CASTLE_MOON",
    "MAGICAL_TREE", "VEGETATION", "WATERFALLS", "FLOATING_ROCKS", "CRYSTALS",
    "ATMOSPHERE", "LIGHTING_DAY", "LIGHTING_SUNSET", "LIGHTING_NIGHT", "CAMERAS",
]
R = random.Random(SEED)


# --------------------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------------------
def log(*a):
    print("[AETHERIA]", *a)


def project_root():
    try:
        d = os.path.dirname(os.path.abspath(__file__))
        if os.path.basename(d).lower() == "scripts":
            return os.path.dirname(d)
    except NameError:
        pass
    if bpy.data.filepath:
        return os.path.dirname(bpy.data.filepath)
    return os.path.join(os.path.expanduser("~"), "Documents", "AETHERIA_Project")


def smoothstep(a, b, x):
    if a == b:
        return 0.0 if x < a else 1.0
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def nz(x, y, z=0.0):
    """Perlin noise in roughly [-1, 1]."""
    return noise.noise(Vector((x, y, z)))


def fbm(x, y, z=0.0, octaves=3):
    s, a, f = 0.0, 1.0, 1.0
    for _ in range(octaves):
        s += a * nz(x * f, y * f, z + 7.3 * f)
        a *= 0.5
        f *= 2.0
    return s


def ensure_collection(name):
    sc = bpy.context.scene
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
    if name not in sc.collection.children:
        sc.collection.children.link(c)
    c[TAG] = True
    return c


def clear_project(scope=None):
    """Remove project-owned objects (inside owned collections) and orphaned owned datablocks.
    scope: optional list of collection names to clear; default = all owned collections."""
    names = scope or OWNED_COLLECTIONS
    for name in names:
        c = bpy.data.collections.get(name)
        if c:
            for o in list(c.all_objects):
                bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for d in list(coll):
            if d.get(TAG) and d.users == 0:
                coll.remove(d)


def finish_object(name, me, coll, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    ob = bpy.data.objects.new(name, me)
    ob[TAG] = True
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    coll.objects.link(ob)
    return ob


def set_smooth(me, smooth=True):
    n = len(me.polygons)
    if n:
        me.polygons.foreach_set("use_smooth", [smooth] * n)
    me.update()


def add_bevel(ob, width=0.05, segments=2, angle=35.0):
    m = ob.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = radians(angle)
    return m


def mat(name):
    return bpy.data.materials[name]


def Tm(c):
    return Matrix.Translation(Vector(c))


# --------------------------------------------------------------------------------------
# MB - mesh builder (primitives merged into one bmesh, per-face material slots)
# --------------------------------------------------------------------------------------
class MB:
    def __init__(self, name, mats):
        self.name = name
        self.mats = list(mats)
        self.bm = bmesh.new()

    def mi(self, m):
        return self.mats.index(m)

    def _tag(self, verts, m):
        i = self.mi(m)
        faces = {f for v in verts if v.is_valid for f in v.link_faces}
        for f in faces:
            f.material_index = i
        return faces

    # ---- primitives -----------------------------------------------------------------
    def box(self, c, s, m, rz=0.0, rx=0.0, ry=0.0):
        M = Tm(c) @ Euler((rx, ry, rz), "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        self._tag(r["verts"], m)

    def cyl(self, c, r, h, m, seg=24, r2=None, rot=None, cap=True):
        """Cylinder / frustum centred at c, axis = local Z (r = bottom radius, r2 = top radius)."""
        r2 = r if r2 is None else r2
        M = Tm(c)
        if rot:
            M = M @ Euler(rot, "XYZ").to_matrix().to_4x4()
        res = bmesh.ops.create_cone(self.bm, cap_ends=cap, cap_tris=False, segments=seg,
                                    radius1=r, radius2=max(r2, 0.0), depth=h, matrix=M)
        self._tag(res["verts"], m)

    def cone(self, c, r, h, m, seg=24):
        self.cyl(c, r, h, m, seg=seg, r2=0.0)

    def sphere(self, c, r, m, seg=16, rings=10, scale=(1, 1, 1)):
        M = Tm(c) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=r, matrix=M)
        self._tag(res["verts"], m)

    def dome(self, c, r, m, seg=24, rings=10, sz=1.0):
        M = Tm(c) @ Matrix.Diagonal((1, 1, sz, 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings * 2, radius=r, matrix=M)
        low = [v for v in res["verts"] if v.co.z < c[2] - 1e-4]
        bmesh.ops.delete(self.bm, geom=low, context="VERTS")
        self._tag([v for v in res["verts"] if v.is_valid], m)

    def gable(self, c, w, d, h, m, rz=0.0, ov=0.35):
        """Gabled roof: base footprint w (x) by d (y), ridge along local y, base plane at c.z."""
        hw, hd = w / 2 + ov, d / 2 + ov
        P = lambda x, y, z: self.bm.verts.new(Tm(c) @ (Matrix.Rotation(rz, 4, "Z") @ Vector((x, y, z))))
        A, B, C, D = P(-hw, -hd, 0), P(hw, -hd, 0), P(hw, hd, 0), P(-hw, hd, 0)
        R1, R2 = P(0, -hd, h), P(0, hd, h)
        i = self.mi(m)
        for vs in ((B, C, R2, R1), (D, A, R1, R2), (A, B, R1), (C, D, R2), (D, C, B, A)):
            f = self.bm.faces.new(vs)
            f.material_index = i

    def _orient(self, faces):
        faces = list(faces)
        if not faces:
            return
        cen = sum((f.calc_center_median() for f in faces), Vector()) / len(faces)
        inward = sum(1 for f in faces if (f.calc_center_median() - cen).dot(f.normal) < 0)
        if inward > len(faces) / 2:
            for f in faces:
                f.normal_flip()

    def tube(self, pts, radii, m, sides=8, cap=True):
        """Tube along polyline pts with per-point radii (float or list). Closed-ended."""
        pts = [Vector(p) for p in pts]
        n = len(pts)
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * n
        rings, prev_n = [], None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            if t.length < 1e-9:
                t = Vector((0, 0, 1))
            t.normalize()
            if prev_n is None:
                ref = Vector((0, 0, 1)) if abs(t.z) < 0.95 else Vector((1, 0, 0))
                nn_ = t.cross(ref).normalized()
            else:
                nn_ = (prev_n - t * prev_n.dot(t))
                nn_ = nn_.normalized() if nn_.length > 1e-9 else prev_n
            prev_n = nn_
            b = t.cross(nn_)
            r = max(radii[i], 1e-3)
            rings.append([self.bm.verts.new(p + (nn_ * cos(2 * pi * k / sides) + b * sin(2 * pi * k / sides)) * r)
                          for k in range(sides)])
        mi = self.mi(m)
        faces = []
        for a, b_ in zip(rings[:-1], rings[1:]):
            for k in range(sides):
                k2 = (k + 1) % sides
                faces.append(self.bm.faces.new((a[k], a[k2], b_[k2], b_[k])))
        if cap:
            faces.append(self.bm.faces.new(rings[0][::-1]))
            faces.append(self.bm.faces.new(rings[-1]))
        for f in faces:
            f.material_index = mi
        self._orient(faces)

    def sweep(self, path, profile, m, scale_fn=None, closed=True, up=(0, 0, 1)):
        """Sweep a 2D profile [(across, up), ...] along a 3D path. closed=True caps the ends."""
        path = [Vector(p) for p in path]
        n, up = len(path), Vector(up)
        rings = []
        for i, p in enumerate(path):
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
            a = t.cross(up)
            a = a.normalized() if a.length > 1e-6 else Vector((1, 0, 0))
            u = a.cross(t).normalized()
            sx, sy = scale_fn(i / max(n - 1, 1)) if scale_fn else (1.0, 1.0)
            rings.append([self.bm.verts.new(p + a * px * sx + u * py * sy) for px, py in profile])
        mi = self.mi(m)
        faces = []
        k = len(profile)
        for A, B in zip(rings[:-1], rings[1:]):
            for j in range(k):
                j2 = (j + 1) % k
                faces.append(self.bm.faces.new((A[j], A[j2], B[j2], B[j])))
        if closed:
            faces.append(self.bm.faces.new(rings[0][::-1]))
            faces.append(self.bm.faces.new(rings[-1]))
        for f in faces:
            f.material_index = mi
        self._orient(faces)

    # ---- output -----------------------------------------------------------------------
    def to_mesh(self, smooth_angle=35.0):
        lim = radians(smooth_angle)
        for e in self.bm.edges:
            if len(e.link_faces) == 2:
                e.smooth = e.calc_face_angle(0.0) < lim
        for f in self.bm.faces:
            f.smooth = True
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        me[TAG] = True
        for m in self.mats:
            me.materials.append(mat(m))
        return me


# --------------------------------------------------------------------------------------
# MATERIALS  (procedural, Cycles/Eevee compatible, Blender 5.x socket names)
# --------------------------------------------------------------------------------------
def _new_mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m[TAG] = True
    m.use_fake_user = True          # keep project materials alive across save/reopen
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (1500, 0)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled"); b.location = (1200, 0)
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, b, out


def N(nt, typ, x=0, y=0, **props):
    n = nt.nodes.new(typ)
    n.location = (x, y)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def S(node, **vals):
    for k, v in vals.items():
        node.inputs[k.replace("_", " ")].default_value = v
    return node


def L(nt, a, b):
    nt.links.new(a, b)


def MATH(nt, op, a, b=None, c=None, clamp=False):
    n = N(nt, "ShaderNodeMath", operation=op)
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            L(nt, v, n.inputs[i])
    return n.outputs[0]


def RAMP(nt, fac, stops):
    n = N(nt, "ShaderNodeValToRGB")
    el = n.color_ramp.elements
    while len(el) < len(stops):
        el.new(1.0)
    for e, (pos, col) in zip(el, stops):
        e.position = pos
        e.color = col
    if fac is not None:
        L(nt, fac, n.inputs["Fac"])
    return n.outputs["Color"]


def MIXC(nt, fac, a, b, blend="MIX"):
    n = N(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    for idx, v in ((0, fac), (6, a), (7, b)):
        if v is None:
            continue
        if isinstance(v, (int, float, tuple, list)):
            n.inputs[idx].default_value = v
        else:
            L(nt, v, n.inputs[idx])
    return n.outputs[2]


def NOISE(nt, vec, scale, detail=4.0, rough=0.5, distortion=0.0):
    n = N(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    S(n, Scale=scale, Detail=detail, Roughness=rough, Distortion=distortion)
    if vec is not None:
        L(nt, vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def MAPR(nt, val, a0, a1, b0=0.0, b1=1.0, clamp=True):
    n = N(nt, "ShaderNodeMapRange")
    n.clamp = clamp
    S(n, From_Min=a0, From_Max=a1, To_Min=b0, To_Max=b1)
    if isinstance(val, (int, float)):
        n.inputs["Value"].default_value = val
    else:
        L(nt, val, n.inputs["Value"])
    return n.outputs["Result"]


def BUMP(nt, height, strength=0.5, distance=0.05, normal=None):
    n = N(nt, "ShaderNodeBump")
    S(n, Strength=strength, Distance=distance)
    L(nt, height, n.inputs["Height"])
    if normal is not None:
        L(nt, normal, n.inputs["Normal"])
    return n.outputs["Normal"]


def MAPPING(nt, vec, scale=(1, 1, 1), loc=(0, 0, 0)):
    n = N(nt, "ShaderNodeMapping")
    n.inputs["Scale"].default_value = scale
    n.inputs["Location"].default_value = loc
    L(nt, vec, n.inputs["Vector"])
    return n.outputs["Vector"]


def PSET(b, **vals):
    """Set Principled inputs (underscores -> spaces)."""
    for k, v in vals.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return b


def mat_simple(name, color, rough=0.6, metal=0.0, emit=None, emit_strength=0.0, **extra):
    m, nt, b, o = _new_mat(name)
    PSET(b, Base_Color=color, Roughness=rough, Metallic=metal)
    if emit:
        PSET(b, Emission_Color=emit, Emission_Strength=emit_strength)
    if extra:
        PSET(b, **extra)
    return m


def mat_metal(name, color, rough=0.3, metal=1.0, wear=0.1):
    m, nt, b, o = _new_mat(name)
    tc = N(nt, "ShaderNodeTexCoord")
    n = NOISE(nt, tc.outputs["Object"], 4.0, 6.0, 0.55)
    PSET(b, Base_Color=color, Metallic=metal)
    L(nt, MAPR(nt, n, 0.3, 0.7, max(rough - wear, 0.02), rough + wear), b.inputs["Roughness"])
    L(nt, BUMP(nt, NOISE(nt, tc.outputs["Object"], 18.0, 5.0), 0.12, 0.02), b.inputs["Normal"])
    return m


def mat_wood(name="M_Wood", dark=(0.05, 0.027, 0.012, 1), light=(0.21, 0.115, 0.05, 1)):
    m, nt, b, o = _new_mat(name)
    tc = N(nt, "ShaderNodeTexCoord")
    mp = MAPPING(nt, tc.outputs["Object"], (5.0, 5.0, 0.9))
    grain = NOISE(nt, mp, 3.0, 8.0, 0.6, 0.4)
    PSET(b, Roughness=0.7)
    L(nt, RAMP(nt, grain, [(0.25, dark), (0.7, light)]), b.inputs["Base Color"])
    L(nt, BUMP(nt, grain, 0.6, 0.03), b.inputs["Normal"])
    return m


def mat_masonry(name, ca, cb, course=0.9, bw=1.7, moss=0.0, rough=0.85, metal=0.0, bump=0.9,
                grout=(0.035, 0.03, 0.026, 1), moss_col=(0.05, 0.14, 0.03, 1), base_dark=0.0):
    """Procedural block masonry using object-space coordinates (works on any wall orientation)."""
    m, nt, b, o = _new_mat(name)
    tc = N(nt, "ShaderNodeTexCoord")
    sep = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, tc.outputs["Object"], sep.inputs[0])
    zc = MATH(nt, "DIVIDE", sep.outputs["Z"], course)
    row = MATH(nt, "FLOOR", zc)
    fz = MATH(nt, "FRACT", zc)
    u = MATH(nt, "DIVIDE", MATH(nt, "ADD", sep.outputs["X"], sep.outputs["Y"]), bw)
    u2 = MATH(nt, "ADD", u, MATH(nt, "MULTIPLY", row, 0.37))
    fu = MATH(nt, "FRACT", u2)
    dz = MATH(nt, "MULTIPLY", MATH(nt, "MINIMUM", fz, MATH(nt, "SUBTRACT", 1.0, fz)), course)
    du = MATH(nt, "MULTIPLY", MATH(nt, "MINIMUM", fu, MATH(nt, "SUBTRACT", 1.0, fu)), bw)
    h = MATH(nt, "DIVIDE", MATH(nt, "MINIMUM", dz, du), 0.1 * min(course, bw) + 0.03, clamp=True)
    cid = N(nt, "ShaderNodeCombineXYZ")
    L(nt, MATH(nt, "FLOOR", u2), cid.inputs["X"])
    L(nt, row, cid.inputs["Y"])
    wn = N(nt, "ShaderNodeTexWhiteNoise", noise_dimensions="3D")
    L(nt, cid.outputs[0], wn.inputs["Vector"])
    block = MIXC(nt, wn.outputs["Value"], ca, cb)
    big = NOISE(nt, tc.outputs["Object"], 0.22, 6.0, 0.55)
    block = MIXC(nt, 0.55, block, RAMP(nt, big, [(0.25, (0.62, 0.62, 0.62, 1)), (0.75, (1.08, 1.08, 1.08, 1))]), "MULTIPLY")
    col = MIXC(nt, MATH(nt, "SUBTRACT", 1.0, h), block, grout)
    geo = N(nt, "ShaderNodeNewGeometry")
    nsep = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, geo.outputs["Normal"], nsep.inputs[0])
    if moss > 0:
        top = MAPR(nt, nsep.outputs["Z"], 0.25, 0.85, 0.0, 1.0)
        low = MAPR(nt, sep.outputs["Z"], 0.2, 3.5, 1.0, 0.0)
        patch = MAPR(nt, NOISE(nt, tc.outputs["Object"], 0.45, 7.0, 0.6), 0.38, 0.62, 0.0, 1.0)
        mm = MATH(nt, "MULTIPLY", MATH(nt, "MAXIMUM", top, MATH(nt, "MULTIPLY", low, 0.7)), patch)
        col = MIXC(nt, MATH(nt, "MULTIPLY", mm, moss, clamp=True), col, moss_col)
    if base_dark > 0:
        low2 = MAPR(nt, sep.outputs["Z"], 0.0, 2.2, base_dark, 0.0)
        col = MIXC(nt, low2, col, (0.02, 0.02, 0.018, 1), "MIX")
    PSET(b, Metallic=metal, Roughness=rough, Specular_IOR_Level=0.35)
    L(nt, col, b.inputs["Base Color"])
    fine = NOISE(nt, tc.outputs["Object"], 14.0, 8.0, 0.6)
    bh = MATH(nt, "ADD", MATH(nt, "MULTIPLY", h, 0.8), MATH(nt, "MULTIPLY", fine, 0.2))
    L(nt, BUMP(nt, bh, bump, 0.08), b.inputs["Normal"])
    return m


def mat_leaf(name, rough=0.55, emit_from_alpha=False, sss=0.2):
    m, nt, b, o = _new_mat(name)
    vc = N(nt, "ShaderNodeVertexColor", layer_name="Col")
    L(nt, vc.outputs["Color"], b.inputs["Base Color"])
    PSET(b, Roughness=rough, Subsurface_Weight=sss, Subsurface_Scale=0.25, Subsurface_Radius=(0.3, 0.8, 0.2),
         Specular_IOR_Level=0.35)
    if emit_from_alpha:
        PSET(b, Emission_Color=(0.12, 0.85, 1.0, 1))
        L(nt, MATH(nt, "MULTIPLY", vc.outputs["Alpha"], 2.2), b.inputs["Emission Strength"])
    return m


def build_materials():
    # ---------- terrain ----------
    m, nt, b, o = _new_mat("M_Grass")
    geo = N(nt, "ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    n1 = NOISE(nt, pos, 0.4, 6.0, 0.55)
    n2 = NOISE(nt, pos, 0.05, 3.0, 0.5)
    cA = RAMP(nt, n1, [(0.3, (0.025, 0.11, 0.025, 1)), (0.55, (0.055, 0.19, 0.04, 1)), (0.8, (0.11, 0.28, 0.06, 1))])
    cB = MIXC(nt, MAPR(nt, n2, 0.45, 0.72, 0.0, 0.45), cA, (0.22, 0.27, 0.06, 1))
    vm = N(nt, "ShaderNodeVertexColor", layer_name="mask")
    sc_ = N(nt, "ShaderNodeSeparateColor")
    L(nt, vm.outputs["Color"], sc_.inputs["Color"])
    cC = MIXC(nt, MATH(nt, "MULTIPLY", sc_.outputs["Red"], 0.95, clamp=True), cB, (0.30, 0.25, 0.16, 1))
    cD = MIXC(nt, MATH(nt, "MULTIPLY", sc_.outputs["Green"], 0.9, clamp=True), cC, (0.17, 0.125, 0.07, 1))
    nsep = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, geo.outputs["Normal"], nsep.inputs[0])
    slope = MAPR(nt, nsep.outputs["Z"], 0.62, 0.84, 1.0, 0.0)
    rockc = RAMP(nt, NOISE(nt, pos, 1.2, 8.0), [(0.3, (0.12, 0.105, 0.085, 1)), (0.7, (0.24, 0.21, 0.17, 1))])
    cE = MIXC(nt, slope, cD, rockc)
    PSET(b, Roughness=0.78, Specular_IOR_Level=0.3)
    L(nt, cE, b.inputs["Base Color"])
    L(nt, BUMP(nt, MATH(nt, "ADD", n1, MATH(nt, "MULTIPLY", slope, 0.6)), 0.4, 0.06), b.inputs["Normal"])

    m, nt, b, o = _new_mat("M_Soil")
    tc = N(nt, "ShaderNodeTexCoord")
    nn_ = NOISE(nt, tc.outputs["Object"], 0.8, 8.0)
    L(nt, RAMP(nt, nn_, [(0.25, (0.07, 0.042, 0.025, 1)), (0.7, (0.19, 0.12, 0.07, 1))]), b.inputs["Base Color"])
    PSET(b, Roughness=0.95)
    L(nt, BUMP(nt, nn_, 0.8, 0.06), b.inputs["Normal"])

    m, nt, b, o = _new_mat("M_RockCliff")
    geo = N(nt, "ShaderNodeNewGeometry")
    mp = MAPPING(nt, geo.outputs["Position"], (0.07, 0.07, 0.55))
    strata = NOISE(nt, mp, 1.0, 5.0, 0.6, 0.3)
    base = RAMP(nt, strata, [(0.0, (0.07, 0.065, 0.06, 1)), (0.38, (0.17, 0.145, 0.115, 1)),
                              (0.65, (0.24, 0.205, 0.16, 1)), (1.0, (0.11, 0.10, 0.09, 1))])
    wv = N(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SAW")
    S(wv, Scale=0.28, Distortion=5.0, Detail=2.0)
    L(nt, geo.outputs["Position"], wv.inputs["Vector"])
    base = MIXC(nt, 0.4, base, RAMP(nt, wv.outputs["Fac"], [(0.0, (0.7, 0.7, 0.7, 1)), (1.0, (1.15, 1.12, 1.05, 1))]), "MULTIPLY")
    nsep = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, geo.outputs["Normal"], nsep.inputs[0])
    top = MAPR(nt, nsep.outputs["Z"], 0.45, 0.8, 0.0, 1.0)
    patch = MAPR(nt, NOISE(nt, geo.outputs["Position"], 0.3, 6.0), 0.4, 0.6, 0.0, 1.0)
    base = MIXC(nt, MATH(nt, "MULTIPLY", top, patch), base, (0.045, 0.13, 0.03, 1))
    PSET(b, Roughness=0.9, Specular_IOR_Level=0.25)
    L(nt, base, b.inputs["Base Color"])
    fine = NOISE(nt, geo.outputs["Position"], 2.2, 12.0, 0.65)
    L(nt, BUMP(nt, MATH(nt, "ADD", fine, MATH(nt, "MULTIPLY", strata, 0.6)), 0.9, 0.2), b.inputs["Normal"])

    # ---------- castle stone / roofs ----------
    mat_masonry("M_SunStone", (0.62, 0.55, 0.42, 1), (0.74, 0.67, 0.52, 1), course=0.85, bw=1.6, rough=0.8)
    mat_masonry("M_ForestStone", (0.26, 0.27, 0.23, 1), (0.34, 0.35, 0.29, 1), course=1.0, bw=1.9, moss=0.85,
                rough=0.92, bump=1.2, base_dark=0.25)
    mat_masonry("M_MoonStone", (0.55, 0.60, 0.70, 1), (0.68, 0.73, 0.84, 1), course=0.8, bw=1.5, rough=0.55, bump=0.6,
                grout=(0.05, 0.06, 0.09, 1))
    mat_masonry("M_SunRoof", (0.72, 0.46, 0.12, 1), (0.88, 0.62, 0.22, 1), course=0.55, bw=0.8, rough=0.35, metal=0.75, bump=0.7,
                grout=(0.13, 0.07, 0.02, 1))
    mat_masonry("M_ForestRoof", (0.07, 0.13, 0.05, 1), (0.16, 0.24, 0.08, 1), course=0.5, bw=0.7, moss=0.6, rough=0.9, bump=0.9,
                grout=(0.02, 0.03, 0.015, 1))
    mat_masonry("M_MoonRoof", (0.045, 0.075, 0.19, 1), (0.10, 0.15, 0.32, 1), course=0.5, bw=0.75, rough=0.28, metal=0.35, bump=0.6,
                grout=(0.015, 0.02, 0.05, 1))
    mat_masonry("M_Cobble", (0.28, 0.26, 0.22, 1), (0.40, 0.37, 0.31, 1), course=0.7, bw=1.1, rough=0.9, bump=1.0)

    mat_metal("M_Gold", (1.0, 0.68, 0.22, 1), rough=0.28)
    mat_metal("M_Bronze", (0.52, 0.31, 0.15, 1), rough=0.42, wear=0.15)
    mat_metal("M_Silver", (0.80, 0.85, 0.95, 1), rough=0.22)
    mat_wood("M_Wood")
    mat_wood("M_WoodDark", (0.025, 0.014, 0.008, 1), (0.1, 0.06, 0.03, 1))

    # ---------- emissive ----------
    mat_simple("M_WindowWarm", (0.05, 0.03, 0.01, 1), 0.3, emit=(1.0, 0.58, 0.2, 1), emit_strength=5.0)
    mat_simple("M_WindowCool", (0.02, 0.04, 0.06, 1), 0.2, emit=(0.55, 0.82, 1.0, 1), emit_strength=4.5)
    mat_simple("M_Lantern", (0.05, 0.03, 0.01, 1), 0.3, emit=(1.0, 0.66, 0.26, 1), emit_strength=9.0)
    mat_simple("M_DarkInterior", (0.006, 0.005, 0.005, 1), 1.0)
    mat_simple("M_BannerSun", (0.45, 0.035, 0.03, 1), 0.7, Sheen_Weight=0.5)
    mat_simple("M_BannerForest", (0.05, 0.22, 0.07, 1), 0.7, Sheen_Weight=0.5)
    mat_simple("M_BannerMoon", (0.09, 0.14, 0.45, 1), 0.55, Sheen_Weight=0.5)
    mat_simple("M_PlasterWarm", (0.80, 0.72, 0.58, 1), 0.85)

    # ---------- crystals ----------
    for nm, col, em in (("M_Crystal", (0.10, 0.75, 0.85, 1), (0.08, 0.85, 1.0, 1)),
                        ("M_CrystalBlue", (0.35, 0.45, 0.95, 1), (0.30, 0.55, 1.0, 1))):
        m, nt, b, o = _new_mat(nm)
        tc = N(nt, "ShaderNodeTexCoord")
        var = NOISE(nt, tc.outputs["Object"], 2.5, 3.0)
        PSET(b, Base_Color=col, Roughness=0.06, IOR=1.55, Transmission_Weight=0.65, Emission_Color=em, Specular_IOR_Level=0.8)
        L(nt, MAPR(nt, var, 0.3, 0.7, 0.6, 2.4), b.inputs["Emission Strength"])

    # ---------- magical tree ----------
    m, nt, b, o = _new_mat("M_TreeBark")
    tc = N(nt, "ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    bark_n = NOISE(nt, MAPPING(nt, obj, (2.6, 2.6, 0.55)), 1.8, 12.0, 0.62, 0.35)
    PSET(b, Roughness=0.9)
    L(nt, RAMP(nt, bark_n, [(0.3, (0.035, 0.028, 0.024, 1)), (0.7, (0.13, 0.105, 0.085, 1))]), b.inputs["Base Color"])
    L(nt, BUMP(nt, bark_n, 1.4, 0.12), b.inputs["Normal"])
    vor = N(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", voronoi_dimensions="3D")
    S(vor, Scale=0.9, Randomness=1.0)
    L(nt, MAPPING(nt, obj, (1.0, 1.0, 0.45)), vor.inputs["Vector"])
    vein = MAPR(nt, vor.outputs["Distance"], 0.015, 0.075, 1.0, 0.0)
    brk = MAPR(nt, NOISE(nt, obj, 0.35, 4.0), 0.42, 0.62, 0.0, 1.0)
    PSET(b, Emission_Color=(0.04, 0.82, 0.95, 1))
    L(nt, MATH(nt, "MULTIPLY", MATH(nt, "MULTIPLY", vein, brk), 3.2), b.inputs["Emission Strength"])

    mat_leaf("M_TreeLeaves", 0.5, emit_from_alpha=True, sss=0.3)
    mat_leaf("M_Foliage", 0.6)
    mat_leaf("M_Ivy", 0.5, sss=0.15)
    mat_leaf("M_Grass_Blades", 0.7, sss=0.35)
    mat_simple("M_Bark_Veg", (0.07, 0.05, 0.035, 1), 0.95)
    for nm, col in (("M_FlowerWhite", (0.9, 0.9, 0.85, 1)), ("M_FlowerGold", (0.95, 0.65, 0.1, 1)),
                    ("M_FlowerViolet", (0.35, 0.18, 0.7, 1)), ("M_FlowerPink", (0.85, 0.3, 0.45, 1))):
        mat_simple(nm, col, 0.5)
    mat_simple("M_RockVeg", (0.2, 0.18, 0.15, 1), 0.92)

    # ---------- water ----------
    m, nt, b, o = _new_mat("M_Water")
    tc = N(nt, "ShaderNodeTexCoord")
    r1 = NOISE(nt, MAPPING(nt, tc.outputs["Object"], (1.0, 1.0, 1.0)), 1.6, 6.0, 0.5)
    r2 = NOISE(nt, tc.outputs["Object"], 7.0, 4.0, 0.5)
    PSET(b, Base_Color=(0.02, 0.33, 0.35, 1), Roughness=0.025, IOR=1.333, Transmission_Weight=1.0, Specular_IOR_Level=0.7)
    L(nt, BUMP(nt, MATH(nt, "ADD", r1, MATH(nt, "MULTIPLY", r2, 0.4)), 0.12, 0.1), b.inputs["Normal"])

    m, nt, b, o = _new_mat("M_Waterfall")
    tc = N(nt, "ShaderNodeTexCoord")
    uvv = tc.outputs["UV"]
    st = NOISE(nt, MAPPING(nt, uvv, (16.0, 2.2, 1.0)), 1.0, 4.0, 0.55, 0.6)
    sx = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, uvv, sx.inputs[0])
    edge = MATH(nt, "POWER", MATH(nt, "MULTIPLY", MATH(nt, "MULTIPLY", sx.outputs["X"], MATH(nt, "SUBTRACT", 1.0, sx.outputs["X"])), 4.0), 0.55)
    topfade = MAPR(nt, sx.outputs["Y"], 0.0, 0.06, 0.0, 1.0)
    alpha = MATH(nt, "MULTIPLY", MATH(nt, "MULTIPLY", MAPR(nt, st, 0.3, 0.62, 0.15, 1.0), edge), topfade, clamp=True)
    PSET(b, Base_Color=(0.78, 0.94, 1.0, 1), Roughness=0.25, Emission_Color=(0.55, 0.88, 1.0, 1), Emission_Strength=0.18,
         Coat_Weight=0.0)
    tr = N(nt, "ShaderNodeBsdfTransparent")
    mx = N(nt, "ShaderNodeMixShader")
    L(nt, alpha, mx.inputs[0]); L(nt, tr.outputs[0], mx.inputs[1]); L(nt, b.outputs["BSDF"], mx.inputs[2])
    L(nt, mx.outputs[0], o.inputs["Surface"])

    # ---------- paths / atmosphere ----------
    m, nt, b, o = _new_mat("M_StonePath")
    tc = N(nt, "ShaderNodeTexCoord")
    ve = N(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", voronoi_dimensions="2D")
    S(ve, Scale=0.5, Randomness=1.0)
    L(nt, tc.outputs["Object"], ve.inputs["Vector"])
    vf = N(nt, "ShaderNodeTexVoronoi", feature="F1", voronoi_dimensions="2D")
    S(vf, Scale=0.5, Randomness=1.0)
    L(nt, tc.outputs["Object"], vf.inputs["Vector"])
    cellc = RAMP(nt, vf.outputs["Color"], [(0.0, (0.22, 0.2, 0.17, 1)), (1.0, (0.46, 0.42, 0.35, 1))])
    gap = MAPR(nt, ve.outputs["Distance"], 0.0, 0.07, 0.0, 1.0)
    L(nt, MIXC(nt, gap, (0.04, 0.035, 0.03, 1), cellc), b.inputs["Base Color"])
    PSET(b, Roughness=0.88)
    L(nt, BUMP(nt, MATH(nt, "ADD", gap, MATH(nt, "MULTIPLY", NOISE(nt, tc.outputs["Object"], 6.0, 6.0), 0.3)), 1.0, 0.08), b.inputs["Normal"])

    m, nt, b, o = _new_mat("M_Cloud")
    geo = N(nt, "ShaderNodeNewGeometry")
    ns = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, geo.outputs["Normal"], ns.inputs[0])
    cc = RAMP(nt, ns.outputs["Z"], [(-0.6, (0.50, 0.58, 0.76, 1)), (0.1, (0.82, 0.86, 0.95, 1)), (0.8, (1.0, 1.0, 1.0, 1))])
    L(nt, cc, b.inputs["Base Color"])
    PSET(b, Roughness=1.0, Subsurface_Weight=0.35, Subsurface_Scale=1.0, Subsurface_Radius=(1.0, 1.0, 1.0), Specular_IOR_Level=0.0)
    tc = N(nt, "ShaderNodeTexCoord")
    L(nt, BUMP(nt, NOISE(nt, tc.outputs["Object"], 0.9, 8.0, 0.6), 0.5, 0.3), b.inputs["Normal"])

    m, nt, b, o = _new_mat("M_DistantRock")
    geo = N(nt, "ShaderNodeNewGeometry")
    ns = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, geo.outputs["Normal"], ns.inputs[0])
    nn_ = NOISE(nt, geo.outputs["Position"], 0.02, 6.0)
    rc = RAMP(nt, nn_, [(0.3, (0.10, 0.13, 0.19, 1)), (0.7, (0.22, 0.27, 0.36, 1))])
    gc = MIXC(nt, MAPR(nt, ns.outputs["Z"], 0.5, 0.8, 0.0, 1.0), rc, (0.07, 0.17, 0.12, 1))
    L(nt, gc, b.inputs["Base Color"])
    PSET(b, Roughness=1.0, Specular_IOR_Level=0.1)
    build_materials_extra()
    return [x.name for x in bpy.data.materials if x.get(TAG)]


# --------------------------------------------------------------------------------------
# WORLD LAYOUT  (single source of truth: every stage places objects from these values)
# --------------------------------------------------------------------------------------
ISLAND_R0 = 75.0
TX, TY = 0.0, 12.0                       # magical tree
# key: (cx, cy, ground height, flat radius, blend radius)
SITES = {
    "SUN":    (-44.0,  -3.0, 3.8, 15.0, 25.0),
    "FOREST": ( 44.0,  -6.0, 2.6, 15.0, 25.0),
    "MOON":   (  3.0,  54.0, 9.0, 14.0, 24.0),
    "TREE":   (  0.0,  12.0, 3.0, 18.0, 28.0),
    "POND":   (-10.0, -32.0, 1.9, 12.0, 26.0),
}
RING_R, RING_HW, RING_BOTTOM, RING_WATER = 13.5, 2.3, 1.45, 2.15      # moat around the tree
POND_C, POND_R, POND_BOTTOM, POND_WATER = (-10.0, -32.0), 10.0, 0.25, 1.15
CLOUD_TOP = -112.0                         # top of the sea of clouds (world z)


def castle_yaw(key):
    cx, cy = SITES[key][0], SITES[key][1]
    return atan2(TY - cy, TX - cx)           # local +X of every castle faces the central tree


def castle_to_world(key, local):
    cx, cy, cz = SITES[key][:3]
    v = Matrix.Rotation(castle_yaw(key), 3, "Z") @ Vector((local[0], local[1], 0.0))
    lz = local[2] if len(local) > 2 else 0.0
    return Vector((cx + v.x, cy + v.y, cz + lz))


def rim_radius(th):
    c, s = cos(th), sin(th)
    return ISLAND_R0 * (1.0 + 0.13 * nz(c * 1.4, s * 1.4, 0.5) + 0.07 * nz(c * 3.1, s * 3.1, 2.7)
                        + 0.035 * nz(c * 7.0, s * 7.0, 5.1))


def rim_point(angle_deg, k=1.0):
    th = radians(angle_deg)
    r = rim_radius(th) * k
    return (r * cos(th), r * sin(th))


def _line(p0, p1, z0, z1, n):
    pts = []
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L_ = hypot(dx, dy) or 1.0
    nx, ny = -dy / L_, dx / L_
    for i in range(n + 1):
        t = i / n
        w = sin(t * pi * 2.0) * 0.9 * (1 - t) * t * 4
        pts.append((p0[0] + dx * t + nx * w, p0[1] + dy * t + ny * w, lerp(z0, z1, t)))
    return pts


def make_channels():
    e2 = rim_point(-112, 0.985); e3 = rim_point(-53, 0.985); e4 = rim_point(133, 0.985); e5 = rim_point(38, 0.985)
    return {
        "CH_RingToPond": dict(hw=1.5, pts=[(-3.5, -1.04, 1.45), (-4.6, -8.0, 1.30), (-6.4, -15.0, 1.00), (-7.9, -21.5, 0.65)]),
        "CH_PondFall":   dict(hw=1.6, pts=_line((-11.0, -41.9), e2, 0.65, -1.6, 6), fall=True),
        "CH_ForestFall": dict(hw=1.6, pts=[(3.5, -1.04, 1.45), (13.0, -13.0, 1.1), (24.0, -27.0, 0.6), (36.0, -43.0, 0.0)]
                              + _line((36.0, -43.0), e3, 0.0, -1.5, 3)[1:], fall=True),
        "CH_BackLeftFall":  dict(hw=1.25, pts=[(-31.0, 37.0, 2.4)] + _line((-37.0, 44.0), e4, 1.8, -1.2, 4), fall=True),
        "CH_BackRightFall": dict(hw=1.25, pts=[(33.0, 33.0, 2.4)] + _line((41.0, 41.0), e5, 1.9, -1.2, 4), fall=True),
    }


CHANNELS = make_channels()


def path_defs():
    """Stone paths (2D polylines) joining the three castle gates to the moat bridges."""
    out = {}
    for key in ("SUN", "FOREST", "MOON"):
        cx, cy = SITES[key][:2]
        ang = atan2(cy - TY, cx - TX)
        bridge_out = (TX + 17.0 * cos(ang), TY + 17.0 * sin(ang))
        gate = castle_to_world(key, (17.0, 0.0))
        mid = ((bridge_out[0] + gate.x) / 2 + 1.2 * sin(ang), (bridge_out[1] + gate.y) / 2 - 1.2 * cos(ang))
        out["PATH_" + key] = [bridge_out, mid, (gate.x, gate.y)]
    return out


def _seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 == 0 else clamp(((px - ax) * vx + (py - ay) * vy) / L2)
    qx, qy = ax + vx * t, ay + vy * t
    return hypot(px - qx, py - qy), t


def carve(x, y, h):
    d = hypot(x - TX, y - TY)
    w = 1.0 - smoothstep(RING_HW * 0.55, RING_HW * 1.5, abs(d - RING_R))
    if w > 0:
        h = min(h, lerp(h, RING_BOTTOM, w))
    dp = hypot(x - POND_C[0], y - POND_C[1])
    w = 1.0 - smoothstep(POND_R * 0.5, POND_R * 1.25, dp)
    if w > 0:
        h = min(h, lerp(h, POND_BOTTOM, w))
    for ch in CHANNELS.values():
        pts, hw = ch["pts"], ch["hw"]
        for a, b in zip(pts[:-1], pts[1:]):
            dist, t = _seg_dist(x, y, a[0], a[1], b[0], b[1])
            w = 1.0 - smoothstep(hw * 0.6, hw * 1.6, dist)
            if w > 0:
                h = min(h, lerp(h, lerp(a[2], b[2], t), w))
    return h


def top_height(x, y):
    r = hypot(x, y)
    th = atan2(y, x)
    u = r / rim_radius(th)
    h = 1.8 + 2.2 * (1.0 - min(u, 1.0) ** 2)
    h += 1.9 * nz(x * 0.03, y * 0.03, 1.7) + 0.8 * nz(x * 0.085, y * 0.085, 3.3) + 0.22 * nz(x * 0.25, y * 0.25, 6.1)
    for key, (cx, cy, ch, fr, br) in SITES.items():
        d = hypot(x - cx, y - cy)
        w = 1.0 - smoothstep(fr, br, d)
        if w > 0:
            h = lerp(h, ch + (0.35 if key == "POND" else 0.28) * nz(x * 0.2, y * 0.2, 9.0), w)
    h += 1.8 * (1.0 - smoothstep(0.0, 10.5, hypot(x - TX, y - TY)))
    h -= 4.2 * smoothstep(0.82, 1.0, u)
    return carve(x, y, h)


def water_dn(x, y):
    """Distance to nearest water body, normalised by its half-width (<1 = in water)."""
    d = hypot(x - TX, y - TY)
    best = abs(d - RING_R) / RING_HW
    best = min(best, hypot(x - POND_C[0], y - POND_C[1]) / POND_R)
    for ch in CHANNELS.values():
        for a, b in zip(ch["pts"][:-1], ch["pts"][1:]):
            best = min(best, _seg_dist(x, y, a[0], a[1], b[0], b[1])[0] / ch["hw"])
    return best


def path_dist(x, y):
    best = 1e9
    for pl in path_defs().values():
        for a, b in zip(pl[:-1], pl[1:]):
            best = min(best, _seg_dist(x, y, a[0], a[1], b[0], b[1])[0])
    return best


# --------------------------------------------------------------------------------------
# TERRAIN
# --------------------------------------------------------------------------------------
_PROFILE = [(0.0, 1.0), (0.06, 0.99), (0.16, 0.935), (0.30, 0.80), (0.48, 0.60), (0.66, 0.38), (0.82, 0.19), (0.93, 0.07), (1.0, 0.0)]


def _prof(s):
    for (s0, f0), (s1, f1) in zip(_PROFILE[:-1], _PROFILE[1:]):
        if s <= s1:
            t = (s - s0) / (s1 - s0)
            t = t * t * (3 - 2 * t) * 0.5 + t * 0.5
            return lerp(f0, f1, t)
    return 0.0


def island_depth(th):
    return 84.0 * (1.0 + 0.14 * nz(cos(th) * 1.1, sin(th) * 1.1, 9.1))


LEAN = (6.0, -4.0)


def side_point(th, rim_r, rim_z, s):
    """Point on the cliff / tapered underside at depth fraction s (0 = rim, 1 = tip)."""
    f = _prof(s)
    ph = 3.0 * nz(cos(th) * 0.9, sin(th) * 0.9, 4.4)
    led = ((s * 8.5 + ph) % 1.0) ** 3 - 0.4
    f *= 1.0 + 0.05 * led * (1.0 - s)
    r = rim_r * f
    x, y = r * cos(th) + LEAN[0] * s * s, r * sin(th) + LEAN[1] * s * s
    z = rim_z - island_depth(th) * (s ** 1.05)
    k = smoothstep(0.02, 0.25, s) * (1.0 - 0.6 * smoothstep(0.85, 1.0, s))
    g = 1.0 + k * (0.13 * fbm(x * 0.05, y * 0.05, z * 0.07, 3) + 0.05 * nz(x * 0.2, y * 0.2, z * 0.25)
                   + 0.09 * nz(cos(th) * 3.2, sin(th) * 3.2, s * 2.2))
    x, y = r * g * cos(th) + LEAN[0] * s * s, r * g * sin(th) + LEAN[1] * s * s
    z += k * 1.6 * nz(x * 0.09, y * 0.09, z * 0.12)
    return (x, y, z)


def build_terrain():
    coll = ensure_collection("TERRAIN")
    SEG, NT, NS = 192, 44, 28
    thetas = [2 * pi * j / SEG for j in range(SEG)]
    rims = [rim_radius(t) for t in thetas]
    verts = [(0.0, 0.0, top_height(0.0, 0.0))]
    for i in range(1, NT + 1):
        rho = i / NT
        for j, t in enumerate(thetas):
            x, y = rho * rims[j] * cos(t), rho * rims[j] * sin(t)
            verts.append((x, y, top_height(x, y)))
    rim_base = 1 + (NT - 1) * SEG
    rim_z = [verts[rim_base + j][2] for j in range(SEG)]
    for k in range(1, NS):
        s = (k / NS) ** 1.35
        for j, t in enumerate(thetas):
            verts.append(side_point(t, rims[j], rim_z[j], s))
    tip = len(verts)
    verts.append((LEAN[0], LEAN[1], rim_z[0] - island_depth(0.0) - 2.0))
    ring_base = lambda r: 1 + (r - 1) * SEG                 # r = 1..NT+NS-1 (NT = rim ring)
    faces, mats = [], []
    for j in range(SEG):
        j2 = (j + 1) % SEG
        faces.append((0, ring_base(1) + j, ring_base(1) + j2)); mats.append(0)
    for r in range(1, NT + NS - 1):
        a, b = ring_base(r), ring_base(r + 1)
        for j in range(SEG):
            j2 = (j + 1) % SEG
            faces.append((a + j, b + j, b + j2, a + j2))
            side_row = r - NT + 1                           # 1-based row below the rim
            mats.append(0 if r < NT else (1 if side_row <= 2 else 2))
    a = ring_base(NT + NS - 1)
    for j in range(SEG):
        faces.append((a + j, tip, a + (j + 1) % SEG)); mats.append(2)
    me = bpy.data.meshes.new("TERRAIN_Island")
    me.from_pydata(verts, [], faces)
    me.update()
    me[TAG] = True
    me.polygons.foreach_set("material_index", mats)
    set_smooth(me, True)
    for nm in ("M_Grass", "M_Soil", "M_RockCliff"):
        me.materials.append(mat(nm))
    # vertex mask: R = wet sand near water, G = dirt near paths / castle courtyards
    attr = me.color_attributes.new(name="mask", type="FLOAT_COLOR", domain="POINT")
    cols = []
    for (x, y, z) in verts:
        wet = 1.0 - smoothstep(1.0, 2.3, water_dn(x, y))
        dirt = 1.0 - smoothstep(1.4, 3.0, path_dist(x, y))
        for key in ("SUN", "FOREST", "MOON"):
            cx, cy = SITES[key][:2]
            dirt = max(dirt, 0.85 * (1.0 - smoothstep(9.0, 14.0, hypot(x - cx, y - cy))))
        dirt = max(dirt, 0.7 * (1.0 - smoothstep(8.0, 11.0, hypot(x - TX, y - TY))))
        cols.extend((wet, dirt, 0.0, 1.0))
    attr.data.foreach_set("color", cols)
    ob = finish_object("TERRAIN_Island", me, coll)
    return ob


# --------------------------------------------------------------------------------------
# WATER  (moat ring, pond, stream ribbons)
# --------------------------------------------------------------------------------------
def densify(pts2, step=1.4):
    out = [pts2[0]]
    for a, b in zip(pts2[:-1], pts2[1:]):
        n = max(1, int(hypot(b[0] - a[0], b[1] - a[1]) / step))
        for i in range(1, n + 1):
            t = i / n
            out.append((lerp(a[0], b[0], t), lerp(a[1], b[1], t)))
    return out


def smooth_polyline(pts, iters=2):
    pts = [list(p) for p in pts]
    for _ in range(iters):
        for i in range(1, len(pts) - 1):
            for k in range(len(pts[i])):
                pts[i][k] = 0.25 * pts[i - 1][k] + 0.5 * pts[i][k] + 0.25 * pts[i + 1][k]
    return [tuple(p) for p in pts]


def channel_curve(name):
    """Dense 2-D centre line + water-surface height for a stream channel (heights follow carved terrain)."""
    ch = CHANNELS[name]
    c2 = smooth_polyline(densify([(p[0], p[1]) for p in ch["pts"]], 1.4), 3)
    out, zprev = [], 99.0
    for (x, y) in c2:
        z = min(top_height(x, y) + 0.55, zprev)
        out.append((x, y, z))
        zprev = z
    return out


def build_water():
    coll = ensure_collection("WATER")
    m = mat("M_Water")
    # moat ring (annulus)
    bm = bmesh.new()
    seg = 128
    ri, ro = RING_R - RING_HW * 1.25, RING_R + RING_HW * 1.25
    vin = [bm.verts.new((TX + ri * cos(2 * pi * i / seg), TY + ri * sin(2 * pi * i / seg), RING_WATER)) for i in range(seg)]
    vout = [bm.verts.new((TX + ro * cos(2 * pi * i / seg), TY + ro * sin(2 * pi * i / seg), RING_WATER)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((vin[i], vout[i], vout[j], vin[j]))
    me = bpy.data.meshes.new("WATER_MoatRing"); bm.to_mesh(me); bm.free(); me[TAG] = True
    set_smooth(me); me.materials.append(m)
    finish_object("WATER_MoatRing", me, coll)
    # pond (disc)
    bm = bmesh.new()
    rr = POND_R * 1.3
    c = bm.verts.new((POND_C[0], POND_C[1], POND_WATER))
    ring = [bm.verts.new((POND_C[0] + rr * cos(2 * pi * i / 96), POND_C[1] + rr * sin(2 * pi * i / 96), POND_WATER)) for i in range(96)]
    for i in range(96):
        bm.faces.new((c, ring[i], ring[(i + 1) % 96]))
    me = bpy.data.meshes.new("WATER_Pond"); bm.to_mesh(me); bm.free(); me[TAG] = True
    for f in me.polygons:
        f.normal_flip() if False else None
    set_smooth(me); me.materials.append(m)
    finish_object("WATER_Pond", me, coll)
    # stream ribbons
    for name, ch in CHANNELS.items():
        cur = channel_curve(name)
        bm = bmesh.new()
        left, right = [], []
        for i, (x, y, z) in enumerate(cur):
            a, b = cur[max(i - 1, 0)], cur[min(i + 1, len(cur) - 1)]
            tx, ty = b[0] - a[0], b[1] - a[1]
            L_ = hypot(tx, ty) or 1.0
            nx, ny = -ty / L_, tx / L_
            w = ch["hw"] * 0.95
            left.append(bm.verts.new((x + nx * w, y + ny * w, z)))
            right.append(bm.verts.new((x - nx * w, y - ny * w, z)))
        for i in range(len(cur) - 1):
            bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
        me = bpy.data.meshes.new("WATER_" + name); bm.to_mesh(me); bm.free(); me[TAG] = True
        set_smooth(me); me.materials.append(m)
        finish_object("WATER_" + name, me, coll)
    return True


# --------------------------------------------------------------------------------------
# LEAF GEOMETRY BUILDER  (kite-shaped leaves with per-leaf vertex colour; used by ivy, bushes, tree canopy)
# --------------------------------------------------------------------------------------
class LeafMB:
    def __init__(self, name, mat_name):
        self.name, self.mat_name = name, mat_name
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Col")

    def leaf(self, pos, d, n, size, color):
        d = Vector(d).normalized()
        n = Vector(n).normalized()
        side = d.cross(n)
        if side.length < 1e-6:
            side = Vector((1, 0, 0)).cross(d)
        side.normalize()
        P = Vector(pos)
        pts = [P, P + d * 0.45 * size + side * 0.30 * size + n * 0.05 * size,
               P + d * size + n * 0.14 * size, P + d * 0.45 * size - side * 0.30 * size + n * 0.05 * size]
        f = self.bm.faces.new([self.bm.verts.new(q) for q in pts])
        for lp in f.loops:
            lp[self.col] = color
        return f

    def to_mesh(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        me[TAG] = True
        me.materials.append(mat(self.mat_name))
        set_smooth(me, True)
        return me


def green(rng, base=(0.05, 0.17, 0.035), var=0.35, a=1.0):
    k = 1.0 + (rng.random() - 0.5) * var * 2
    return (base[0] * k * (0.8 + 0.4 * rng.random()), base[1] * k, base[2] * k * (0.8 + 0.4 * rng.random()), a)


def build_materials_extra():
    mat_simple("M_Moss", (0.06, 0.16, 0.03, 1), 0.95)
    mat_simple("M_Cloth", (0.5, 0.5, 0.5, 1), 0.8)
    for nm in ("M_SunPlinth",):
        mat_masonry(nm, (0.46, 0.41, 0.32, 1), (0.55, 0.5, 0.4, 1), course=0.7, bw=1.4, rough=0.85)


# --------------------------------------------------------------------------------------
# ARCHITECTURE HELPERS
# --------------------------------------------------------------------------------------
def half_cyl(mb, c, r, d, m, seg=20, face=0.0):
    """Upper half of a disc/cylinder with horizontal axis along `face` (arches, tympana, rose windows).
    Built from plain verts/faces (no bmesh.ops) for robustness."""
    rot = Matrix.Rotation(face, 3, "Z")
    ax, sd = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0))
    C, bm, mi = Vector(c), mb.bm, mb.mi(m)
    front, back = [], []
    for k in range(seg + 1):
        a_ = pi * k / seg
        off = sd * (r * cos(a_)) + Vector((0, 0, r * sin(a_)))
        front.append(bm.verts.new(C + off + ax * d / 2))
        back.append(bm.verts.new(C + off - ax * d / 2))
    curved = [bm.faces.new((front[k], front[k + 1], back[k + 1], back[k])) for k in range(seg)]
    cap_f, cap_b = bm.faces.new(front), bm.faces.new(back[::-1])
    for f in curved + [cap_f, cap_b]:
        f.material_index = mi
        f.normal_update()
    if cap_f.normal.dot(ax) < 0:
        cap_f.normal_flip()
    if cap_b.normal.dot(-ax) < 0:
        cap_b.normal_flip()
    for f in curved:
        v = f.calc_center_median() - C
        v -= ax * v.dot(ax)
        if v.dot(f.normal) < 0:
            f.normal_flip()


def disc(mb, c, r, d, m, face=0.0, seg=24):
    mb.cyl(c, r, d, m, seg=seg, rot=(0, pi / 2, face))


def win(mb, pos, face, w, h, glass, frame=None, arch=True):
    x, y, z = pos
    nx, ny = cos(face), sin(face)
    if frame:
        fw, fh = w + 0.55, h + 0.45
        mb.box((x - nx * 0.05, y - ny * 0.05, z), (0.2, fw, fh), frame, rz=face)
        if arch:
            half_cyl(mb, (x - nx * 0.05, y - ny * 0.05, z + fh / 2), fw / 2, 0.2, frame, 14, face)
    mb.box((x, y, z), (0.25, w, h), glass, rz=face)
    if arch:
        half_cyl(mb, (x, y, z + h / 2), w / 2, 0.25, glass, 14, face)


def crenel_line(mb, p0, p1, z, m, step=1.5, w=0.85, d=0.9, h=0.95):
    a, b = Vector(p0), Vector(p1)
    L_ = (b - a).length
    yaw = atan2(b.y - a.y, b.x - a.x)
    n = max(1, int(L_ / step))
    for i in range(n + 1):
        c = a + (b - a) * (i / n)
        if i % 2 == 0:
            mb.box((c.x, c.y, z + h / 2), (w, d, h), m, rz=yaw)


def crenel_ring(mb, c, r, z, n, m, w=0.8, d=0.7, h=0.9):
    for k in range(n):
        if k % 2:
            continue
        phi = 2 * pi * k / n
        mb.box((c[0] + r * cos(phi), c[1] + r * sin(phi), z + h / 2), (d, w, h), m, rz=phi)


def round_tower(mb, c, r, h, stone, roof, trim, glass, roof_h=6.0, taper=0.92, seg=28, bands=(), slits=6,
                slit_z=(0.55,), slit_w=0.5, slit_h=1.7, roof_over=0.55, finial=None, crenel=False, wslit_off=0.0):
    x, y, z0 = c
    mb.cyl((x, y, z0 + h / 2), r, h, stone, seg=seg, r2=r * taper)
    rr = lambda zz: r * (1 - (1 - taper) * zz / h)
    for bz in bands:
        mb.cyl((x, y, z0 + bz), rr(bz) + 0.12, 0.45, trim, seg=seg)
    topr = rr(h)
    mb.cyl((x, y, z0 + h + 0.2), topr + 0.5, 0.5, trim, seg=seg)
    if crenel:
        crenel_ring(mb, (x, y), topr + 0.35, z0 + h + 0.45, max(8, int(2 * pi * topr / 0.85)), stone)
    if roof_h:
        mb.cyl((x, y, z0 + h + 0.45 + roof_h / 2), topr + roof_over, roof_h, roof, seg=seg, r2=0.0)
        if finial:
            mb.cyl((x, y, z0 + h + 0.45 + roof_h + 0.7), 0.07, 1.4, finial, seg=8)
            mb.sphere((x, y, z0 + h + 0.45 + roof_h + 1.5), 0.28, finial, 10, 8)
    for zf in slit_z:
        zz = h * zf
        for k in range(slits):
            phi = 2 * pi * k / slits + wslit_off + zf * 1.3
            win(mb, (x + rr(zz) * cos(phi), y + rr(zz) * sin(phi), z0 + zz), phi, slit_w, slit_h, glass, None, True)


def steps(mb, x0, y, z_top, n, rise, run, width, m, taper=0.4, yaw=0.0):
    for j in range(n):
        top = z_top - rise * (j + 1) + rise
        mb.box((x0 + run * (j + 0.5), y, (top - 0.7) / 2), (run, width - taper * j, top + 0.7), m, rz=0.0)


def banner(mb, pos, h, w, cloth, pole, face=0.0, trim=None, drop=3.2):
    x, y, z = pos
    mb.cyl((x, y, z + h / 2), 0.09, h, pole, seg=8)
    mb.sphere((x, y, z + h + 0.1), 0.17, pole, 8, 6)
    nx, ny = cos(face), sin(face)
    mb.box((x + nx * 0.1, y + ny * 0.1, z + h - drop / 2 - 0.2), (0.06, w, drop), cloth, rz=face)
    if trim:
        mb.box((x + nx * 0.11, y + ny * 0.11, z + h - 0.3), (0.08, w + 0.1, 0.18), trim, rz=face)


def lantern_post(mb, pos, post, glow, h=3.0, cap=None):
    x, y, z = pos
    mb.cyl((x, y, z + h / 2), 0.1, h, post, seg=8)
    mb.box((x, y, z + h + 0.3), (0.5, 0.5, 0.6), glow)
    mb.box((x, y, z + h + 0.68), (0.62, 0.62, 0.1), post)
    mb.cyl((x, y, z + h + 0.95), 0.4, 0.5, cap or post, seg=4, r2=0.0, rot=(0, 0, pi / 4))


def railing(mb, p0, p1, z, m, post_mat=None, h=0.95, step=0.9, thick=0.12):
    a, b = Vector(p0), Vector(p1)
    yaw = atan2(b.y - a.y, b.x - a.x)
    L_ = (b - a).length
    c = (a + b) / 2
    mb.box((c.x, c.y, z + h), (L_, thick, thick), m, rz=yaw)
    n = max(1, int(L_ / step))
    for i in range(n + 1):
        q = a + (b - a) * (i / n)
        mb.box((q.x, q.y, z + h / 2), (thick, thick, h), post_mat or m)


def finish_castle(mb, name, key, coll, bevel=0.05):
    me = mb.to_mesh()
    cx, cy, cz = SITES[key][:3]
    ob = finish_object(name, me, coll, loc=(cx, cy, cz), rot=(0, 0, castle_yaw(key)))
    add_bevel(ob, bevel, 2, 35.0)
    return ob


# --------------------------------------------------------------------------------------
# CASTLE A - KINGDOM OF THE SUN: THE GOLDEN CITADEL
# --------------------------------------------------------------------------------------
SUN_MATS = ["M_SunStone", "M_SunRoof", "M_Gold", "M_WindowWarm", "M_Wood", "M_BannerSun", "M_DarkInterior",
            "M_PlasterWarm", "M_Lantern", "M_Cobble", "M_SunPlinth"]


def sun_walls(mb):
    ST, RF, GD, WG, WD, BN, DK, PL, LN, CB, PB = SUN_MATS
    Z = 1.0
    mb.box((0, 0, Z / 2 - 0.5), (31.5, 26.5, Z + 1.0), PB)       # plinth
    mb.box((1.8, 0, Z + 0.04), (21.5, 20.5, 0.1), CB)             # cobbled court
    # curtain walls with golden cornice + merlons
    H = 6.0
    mb.box((-11.5, 0, Z + H / 2), (1.7, 22.4, H), ST)
    for sy in (-1, 1):
        mb.box((0, sy * 10.8, Z + H / 2), (23.0, 1.7, H), ST)
        mb.box((11.5, sy * 6.9, Z + H / 2), (1.9, 8.6, H), ST)
    for (p0, p1) in (((-11.5, -11.2), (-11.5, 11.2)), ((-11.5, -10.8), (11.5, -10.8)), ((-11.5, 10.8), (11.5, 10.8)),
                     ((11.5, 2.6), (11.5, 11.2)), ((11.5, -2.6), (11.5, -11.2))):
        mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        yaw = atan2(p1[1] - p0[1], p1[0] - p0[0])
        L_ = hypot(p1[0] - p0[0], p1[1] - p0[1])
        mb.box((mid[0], mid[1], Z + H + 0.12), (L_, 2.2, 0.28), GD, rz=yaw)
        crenel_line(mb, p0, p1, Z + H + 0.26, ST, 1.5, 0.85, 1.0, 1.0)

def sun_gatehouse(mb):
    ST, RF, GD, WG, WD, BN, DK, PL, LN, CB, PB = SUN_MATS
    Z = 1.0
    # --- grand gatehouse with tympanum ---
    for sy in (-1, 1):
        mb.box((11.7, sy * 4.4, Z + 5.75), (4.4, 3.6, 11.5), ST)
    mb.box((11.7, 0, Z + 8.35), (4.4, 5.2, 6.3), ST)
    mb.box((9.9, 0, Z + 2.6), (0.3, 5.2, 5.2), DK)
    for sy in (-1, 1):
        mb.box((13.25, sy * 1.3, Z + 2.6), (0.35, 2.5, 5.2), WD)
        for zz in (1.3, 3.0, 4.4):
            mb.box((13.47, sy * 1.3, Z + zz), (0.1, 2.5, 0.22), GD)
    half_cyl(mb, (13.93, 0, Z + 5.2), 2.95, 0.3, GD, 28, 0.0)
    half_cyl(mb, (13.99, 0, Z + 5.2), 2.55, 0.34, WG, 28, 0.0)
    mb.box((13.9, 0, Z + 5.12), (0.3, 5.9, 0.16), GD)
    mb.box((11.7, 0, Z + 11.7), (5.0, 13.0, 0.4), GD)
    crenel_line(mb, (13.9, -6.2), (13.9, 6.2), Z + 11.9, ST, 1.4, 0.8, 0.9, 1.0)
    for sy in (-1, 1):
        round_tower(mb, (11.7, sy * 5.5, Z + 11.9), 1.25, 4.5, ST, RF, GD, WG, 3.6, 0.95, 16, slits=3, slit_z=(0.5,), slit_h=1.3,
                    slit_w=0.35, finial=GD)
        banner(mb, (14.0, sy * 4.4, Z + 3.0), 6.4, 1.5, BN, GD, 0.0, GD, 4.5)
    steps(mb, 14.5, 0, Z, 4, 0.25, 0.9, 7.6, ST)
    for sy in (-1, 1):
        lantern_post(mb, (16.0, sy * 3.4, 0.0), GD, LN, 2.8)

def sun_towers(mb):
    ST, RF, GD, WG, WD, BN, DK, PL, LN, CB, PB = SUN_MATS
    Z = 1.0
    # --- corner towers ---
    for sx in (-1, 1):
        for sy in (-1, 1):
            round_tower(mb, (sx * 11.8, sy * 10.8, Z), 3.3, 15.0, ST, RF, GD, WG, 7.0, 0.92, 32, bands=(5.0, 10.0),
                        slits=6, slit_z=(0.5, 0.78), finial=GD, wslit_off=0.4)

def sun_keep(mb):
    ST, RF, GD, WG, WD, BN, DK, PL, LN, CB, PB = SUN_MATS
    Z = 1.0
    # --- central golden keep ---
    kc = (-3.0, 0.0)
    mb.box((kc[0], kc[1], Z + 7.0), (11.0, 11.0, 14.0), ST)
    mb.box((kc[0], kc[1], Z + 14.15), (12.0, 12.0, 0.4), GD)
    mb.cyl((kc[0], kc[1], Z + 18.4), 4.6, 8.4, ST, seg=32, r2=4.4)
    mb.cyl((kc[0], kc[1], Z + 22.8), 5.1, 0.55, GD, seg=32)
    mb.dome((kc[0], kc[1], Z + 23.05), 4.7, GD, seg=32, rings=12, sz=1.0)
    mb.cyl((kc[0], kc[1], Z + 27.9), 1.0, 2.6, ST, seg=16)
    mb.dome((kc[0], kc[1], Z + 29.15), 1.4, GD, seg=16, rings=8)
    mb.cyl((kc[0], kc[1], Z + 33.0), 0.5, 6.3, GD, seg=10, r2=0.0)
    mb.sphere((kc[0], kc[1], Z + 36.4), 0.35, GD, 10, 8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            round_tower(mb, (kc[0] + sx * 5.5, kc[1] + sy * 5.5, Z), 1.6, 19.0, ST, RF, GD, WG, 4.8, 0.9, 20, bands=(8.0, 14.0),
                        slits=4, slit_z=(0.5, 0.8), slit_w=0.4, slit_h=1.4, finial=GD)
    fx = kc[0] + 5.5                                           # front face of the keep (x = 2.5)
    for y in (-4.0, -1.35, 1.35, 4.0):
        win(mb, (fx, y, Z + 3.4), 0.0, 1.1, 2.4, WG, GD)
        win(mb, (fx, y, Z + 11.2), 0.0, 1.1, 2.4, WG, GD)
    for y in (-2.4, 0.0, 2.4):
        win(mb, (fx, y, Z + 8.1), 0.0, 1.2, 3.0, WG, GD)
    mb.box((fx + 0.9, 0, Z + 6.1), (1.9, 7.6, 0.4), ST)
    mb.box((fx + 0.9, 0, Z + 5.82), (2.0, 7.8, 0.18), GD)
    railing(mb, (fx + 1.82, -3.7), (fx + 1.82, 3.7), Z + 6.3, GD)
    railing(mb, (fx - 0.1, -3.7), (fx + 1.82, -3.7), Z + 6.3, GD)
    railing(mb, (fx - 0.1, 3.7), (fx + 1.82, 3.7), Z + 6.3, GD)
    for sy in (-1, 1):
        for xx in (-6.2, -3.0, 0.2):
            win(mb, (kc[0] + xx * 0.9 - 0.3, sy * 5.5, Z + 3.4), sy * pi / 2, 1.0, 2.2, WG, GD)
            win(mb, (kc[0] + xx * 0.9 - 0.3, sy * 5.5, Z + 8.5), sy * pi / 2, 1.0, 2.2, WG, GD)
            win(mb, (kc[0] + xx * 0.9 - 0.3, sy * 5.5, Z + 12.0), sy * pi / 2, 0.9, 2.0, WG, GD)
    for k in range(8):
        phi = 2 * pi * k / 8 + 0.2
        win(mb, (kc[0] + 4.55 * cos(phi), kc[1] + 4.55 * sin(phi), Z + 18.6), phi, 0.95, 2.4, WG, GD)
    mb.cyl((kc[0], kc[1], Z + 15.9), 5.3, 0.28, GD, seg=32)

def sun_halls(mb):
    ST, RF, GD, WG, WD, BN, DK, PL, LN, CB, PB = SUN_MATS
    Z = 1.0
    # --- barracks halls along the side walls (gold tiled roofs) ---
    for sy in (-1, 1):
        mb.box((-1.5, sy * 8.3, Z + 1.9), (15.0, 3.3, 3.8), PL)
        mb.gable((-1.5, sy * 8.3, Z + 3.8), 3.3, 15.0, 2.0, RF, rz=pi / 2, ov=0.4)
        for xx in (-6.0, -3.6, -1.2, 1.2, 3.6):
            win(mb, (-1.5 + xx, sy * 6.63, Z + 2.0), -sy * pi / 2, 0.8, 1.4, WG, GD)

def sun_fountain(mb):
    ST, RF, GD, WG, WD, BN, DK, PL, LN, CB, PB = SUN_MATS
    Z = 1.0
    # --- fountain ---
    mb.cyl((7.0, 0, Z + 0.35), 2.3, 0.7, ST, seg=28)
    mb.cyl((7.0, 0, Z + 0.78), 2.0, 0.12, GD, seg=28)
    mb.cyl((7.0, 0, Z + 1.7), 0.35, 2.0, GD, seg=12, r2=0.2)
    mb.sphere((7.0, 0, Z + 2.8), 0.4, GD, 12, 8)

SUN_STAGES = [("walls", sun_walls), ("gatehouse", sun_gatehouse), ("towers", sun_towers),
              ("keep", sun_keep), ("halls", sun_halls), ("fountain", sun_fountain)]


def build_castle_sun(stages=None):
    """Build the Golden Citadel. stages=None builds everything; or pass a list of stage names."""
    coll = ensure_collection("CASTLE_SUN")
    mb = MB("CASTLE_Sun_Mesh", SUN_MATS)
    for name, fn_ in SUN_STAGES:
        if stages is None or name in stages:
            fn_(mb)
    me = mb.to_mesh()
    cx, cy, cz = SITES["SUN"][:3]
    ob = finish_object("CASTLE_Sun_GoldenCitadel", me, coll, loc=(cx, cy, cz), rot=(0, 0, castle_yaw("SUN")))
    add_bevel(ob, 0.05, 2, 35.0)
    return ob


# ======================================================================================
# V2 - smoother streams, higher-resolution terrain, softened masks, refined materials
# (added alongside V1; the V1 functions above are kept unchanged for recovery)
# ======================================================================================
def smootherstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * t * (t * (t * 6 - 15) + 10)


V2_HW = {"CH_RingToPond": 2.2, "CH_PondFall": 2.6, "CH_ForestFall": 2.6, "CH_BackLeftFall": 2.1, "CH_BackRightFall": 2.1}
V2_TRENCH = 1.4          # channel bottom is always at least this far below the surrounding ground
V2_WATER_OFFSET = 0.6    # water surface height above the channel bottom
V2_COLLECTION = "TEST_V2_TERRAIN_WATER"


def base_height(x, y):
    """Island ground height WITHOUT stream/pond/moat carving (identical to V1 minus carve())."""
    r = hypot(x, y)
    th = atan2(y, x)
    u = r / rim_radius(th)
    h = 1.8 + 2.2 * (1.0 - min(u, 1.0) ** 2)
    h += 1.9 * nz(x * 0.03, y * 0.03, 1.7) + 0.8 * nz(x * 0.085, y * 0.085, 3.3) + 0.22 * nz(x * 0.25, y * 0.25, 6.1)
    for key, (cx, cy, ch, fr, br) in SITES.items():
        d = hypot(x - cx, y - cy)
        w = 1.0 - smoothstep(fr, br, d)
        if w > 0:
            h = lerp(h, ch + (0.35 if key == "POND" else 0.28) * nz(x * 0.2, y * 0.2, 9.0), w)
    h += 1.8 * (1.0 - smoothstep(0.0, 10.5, hypot(x - TX, y - TY)))
    h -= 4.2 * smoothstep(0.82, 1.0, u)
    return h


def make_profiles_v2():
    prof = {}
    for name, ch in CHANNELS.items():
        ctrl = ch["pts"]
        c2 = smooth_polyline(densify([(p[0], p[1]) for p in ctrl], 0.9), 4)
        zb = []
        for (x, y) in c2:
            best = (1e9, 0.0)
            for a, b in zip(ctrl[:-1], ctrl[1:]):
                d, t = _seg_dist(x, y, a[0], a[1], b[0], b[1])
                if d < best[0]:
                    best = (d, lerp(a[2], b[2], t))
            zb.append(min(best[1], base_height(x, y) - V2_TRENCH))
        for i in range(1, len(zb)):
            zb[i] = min(zb[i], zb[i - 1])
        for _ in range(3):
            zb = [zb[0]] + [0.25 * zb[i - 1] + 0.5 * zb[i] + 0.25 * zb[i + 1] for i in range(1, len(zb) - 1)] + [zb[-1]]
        for i in range(1, len(zb)):
            zb[i] = min(zb[i], zb[i - 1])
        hw = V2_HW[name]
        m = hw * 2.2
        xs, ys = [q[0] for q in c2], [q[1] for q in c2]
        prof[name] = dict(hw=hw, pts=[(q[0], q[1], z) for q, z in zip(c2, zb)],
                          bbox=(min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m))
    return prof


PROFILES = make_profiles_v2()
PATHS_V2 = path_defs()


def carve_v2(x, y, h):
    d = hypot(x - TX, y - TY)
    w = 1.0 - smoothstep(RING_HW * 0.55, RING_HW * 1.5, abs(d - RING_R))
    if w > 0:
        h = min(h, lerp(h, RING_BOTTOM, w))
    dp = hypot(x - POND_C[0], y - POND_C[1])
    w = 1.0 - smoothstep(POND_R * 0.5, POND_R * 1.25, dp)
    if w > 0:
        h = min(h, lerp(h, POND_BOTTOM, w))
    for pr in PROFILES.values():
        b0, b1, c0, c1 = pr["bbox"]
        if x < b0 or x > b1 or y < c0 or y > c1:
            continue
        hw, pts = pr["hw"], pr["pts"]
        for a, b in zip(pts[:-1], pts[1:]):
            dist, t = _seg_dist(x, y, a[0], a[1], b[0], b[1])
            if dist > hw * 2.0:
                continue
            w = 1.0 - smootherstep(hw * 0.5, hw * 2.0, dist)
            if w > 0:
                h = min(h, lerp(h, lerp(a[2], b[2], t), w))
    return h


def top_height_v2(x, y):
    return carve_v2(x, y, base_height(x, y))


def mask_v2(x, y):
    """(wet sand, dirt) vertex masks - tighter and noise-broken so clearings blend into the grass."""
    d = hypot(x - TX, y - TY)
    wet = 1.0 - smoothstep(1.0, 1.9, abs(d - RING_R) / RING_HW)
    wet = max(wet, 1.0 - smoothstep(9.0, 12.5, hypot(x - POND_C[0], y - POND_C[1])))
    for pr in PROFILES.values():
        b0, b1, c0, c1 = pr["bbox"]
        if x < b0 or x > b1 or y < c0 or y > c1:
            continue
        for a, b in zip(pr["pts"][:-1], pr["pts"][1:]):
            wet = max(wet, 1.0 - smoothstep(0.9 * pr["hw"], 1.9 * pr["hw"], _seg_dist(x, y, a[0], a[1], b[0], b[1])[0]))
    wet *= clamp(0.65 + 0.7 * nz(x * 0.4, y * 0.4, 2.2))
    pd = min(_seg_dist(x, y, a[0], a[1], b[0], b[1])[0] for pl in PATHS_V2.values() for a, b in zip(pl[:-1], pl[1:]))
    dirt = 0.8 * (1.0 - smoothstep(1.4, 3.4, pd))
    for key in ("SUN", "FOREST", "MOON"):
        cx, cy = SITES[key][:2]
        dirt = max(dirt, 0.55 * (1.0 - smoothstep(7.0, 13.0, hypot(x - cx, y - cy))))
    dirt = max(dirt, 0.4 * (1.0 - smoothstep(8.0, 11.0, d)))
    dirt *= clamp(0.6 + 0.8 * (0.5 + 0.5 * nz(x * 0.15, y * 0.15, 5.5)))
    return wet, dirt


def build_terrain_v2(coll_name=V2_COLLECTION, SEG=360, NT=96, NS=40):
    """Higher-resolution terrain with redesigned stream channels (same silhouette/cliffs/elevation as V1)."""
    coll = ensure_collection(coll_name)
    thetas = [2 * pi * j / SEG for j in range(SEG)]
    rims = [rim_radius(t) for t in thetas]
    verts = [(0.0, 0.0, top_height_v2(0.0, 0.0))]
    for i in range(1, NT + 1):
        rho = i / NT
        for j, t in enumerate(thetas):
            x, y = rho * rims[j] * cos(t), rho * rims[j] * sin(t)
            verts.append((x, y, top_height_v2(x, y)))
    rim_base = 1 + (NT - 1) * SEG
    rim_z = [verts[rim_base + j][2] for j in range(SEG)]
    for k in range(1, NS):
        s = (k / NS) ** 1.35
        for j, t in enumerate(thetas):
            verts.append(side_point(t, rims[j], rim_z[j], s))
    tip = len(verts)
    verts.append((LEAN[0], LEAN[1], rim_z[0] - island_depth(0.0) - 2.0))
    ring_base = lambda r_: 1 + (r_ - 1) * SEG
    faces, mats = [], []
    for j in range(SEG):
        faces.append((0, ring_base(1) + j, ring_base(1) + (j + 1) % SEG)); mats.append(0)
    for r_ in range(1, NT + NS - 1):
        a, b = ring_base(r_), ring_base(r_ + 1)
        for j in range(SEG):
            j2 = (j + 1) % SEG
            faces.append((a + j, b + j, b + j2, a + j2))
            side_row = r_ - NT + 1
            mats.append(0 if r_ < NT else (1 if side_row <= 3 else 2))
    a = ring_base(NT + NS - 1)
    for j in range(SEG):
        faces.append((a + j, tip, a + (j + 1) % SEG)); mats.append(2)
    me = bpy.data.meshes.new("TERRAIN_Island_V2")
    me.from_pydata(verts, [], faces)
    me.update()
    me[TAG] = True
    me.polygons.foreach_set("material_index", mats)
    set_smooth(me, True)
    for nm in ("M_Grass_V2", "M_Soil", "M_RockCliff"):
        me.materials.append(mat(nm))
    attr = me.color_attributes.new(name="mask", type="FLOAT_COLOR", domain="POINT")
    cols = []
    for (x, y, z) in verts:
        wet, dirt = mask_v2(x, y)
        cols.extend((wet, dirt, 0.0, 1.0))
    attr.data.foreach_set("color", cols)
    return finish_object("TERRAIN_Island_V2", me, coll)


def build_water_v2(coll_name=V2_COLLECTION):
    """Moat + pond copied from V1 (unchanged geometry); stream ribbons rebuilt on the V2 channel profiles."""
    coll = ensure_collection(coll_name)
    for nm in ("WATER_MoatRing", "WATER_Pond"):
        src = bpy.data.objects[nm]
        ob = src.copy()
        ob.data = src.data.copy()
        ob.data[TAG] = True
        ob.name = nm + "_V2"
        ob[TAG] = True
        coll.objects.link(ob)
    m = mat("M_Water")
    for name, pr in PROFILES.items():
        pts, hw = pr["pts"], pr["hw"] * 1.45
        bm = bmesh.new()
        L_, R_ = [], []
        for i, (x, y, b) in enumerate(pts):
            p0, p1 = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            tx, ty = p1[0] - p0[0], p1[1] - p0[1]
            ln = hypot(tx, ty) or 1.0
            nx, ny = -ty / ln, tx / ln
            z = b + V2_WATER_OFFSET
            L_.append(bm.verts.new((x + nx * hw, y + ny * hw, z)))
            R_.append(bm.verts.new((x - nx * hw, y - ny * hw, z)))
        for i in range(len(pts) - 1):
            bm.faces.new((L_[i], R_[i], R_[i + 1], L_[i + 1]))
        me = bpy.data.meshes.new("WATER_" + name + "_V2")
        bm.to_mesh(me); bm.free(); me[TAG] = True
        set_smooth(me); me.materials.append(m)
        finish_object("WATER_" + name + "_V2", me, coll)
    return True


# ---- V2 materials (new datablocks; the V1 materials stay untouched) ----
def mat_flagstone(name, scale=0.55, c0=(0.20, 0.155, 0.10, 1), c1=(0.46, 0.37, 0.26, 1)):
    m, nt, b, o = _new_mat(name)
    tc = N(nt, "ShaderNodeTexCoord")
    ve = N(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", voronoi_dimensions="2D")
    S(ve, Scale=scale, Randomness=1.0)
    L(nt, tc.outputs["Object"], ve.inputs["Vector"])
    vf = N(nt, "ShaderNodeTexVoronoi", feature="F1", voronoi_dimensions="2D")
    S(vf, Scale=scale, Randomness=1.0)
    L(nt, tc.outputs["Object"], vf.inputs["Vector"])
    cell = RAMP(nt, vf.outputs["Color"], [(0.0, c0), (1.0, c1)])
    wear = MAPR(nt, NOISE(nt, tc.outputs["Object"], 1.1, 6.0), 0.35, 0.65, 0.8, 1.15)
    cell = MIXC(nt, 0.6, cell, RAMP(nt, wear, [(0.8, (0.8, 0.8, 0.8, 1)), (1.15, (1.1, 1.1, 1.1, 1))]), "MULTIPLY")
    gap = MAPR(nt, ve.outputs["Distance"], 0.0, 0.06 * scale / 0.5, 0.0, 1.0)
    L(nt, MIXC(nt, gap, (0.045, 0.035, 0.026, 1), cell), b.inputs["Base Color"])
    PSET(b, Roughness=0.86, Specular_IOR_Level=0.3)
    L(nt, BUMP(nt, MATH(nt, "ADD", gap, MATH(nt, "MULTIPLY", NOISE(nt, tc.outputs["Object"], 7.0, 6.0), 0.25)), 0.8, 0.06), b.inputs["Normal"])
    return m


def build_materials_v2():
    # warm sandstone for the Golden Citadel (replaces cool grey-white block stone)
    mat_masonry("M_SunSandstone", (0.50, 0.32, 0.165, 1), (0.66, 0.46, 0.25, 1), course=0.95, bw=1.8, rough=0.9, bump=0.7,
                grout=(0.105, 0.066, 0.04, 1))
    mat_masonry("M_SunSandstoneDark", (0.34, 0.215, 0.115, 1), (0.45, 0.30, 0.17, 1), course=0.7, bw=1.4, rough=0.9, bump=0.7,
                grout=(0.07, 0.045, 0.028, 1))
    mat_flagstone("M_Flagstone")
    # terrain grass v2: sand/dirt masks broken up by noise so clearings fade into the grass
    m, nt, b, o = _new_mat("M_Grass_V2")
    geo = N(nt, "ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    n1 = NOISE(nt, pos, 0.4, 6.0, 0.55)
    n2 = NOISE(nt, pos, 0.05, 3.0, 0.5)
    cA = RAMP(nt, n1, [(0.3, (0.025, 0.11, 0.025, 1)), (0.55, (0.055, 0.19, 0.04, 1)), (0.8, (0.11, 0.28, 0.06, 1))])
    cB = MIXC(nt, MAPR(nt, n2, 0.45, 0.72, 0.0, 0.45), cA, (0.22, 0.27, 0.06, 1))
    vm = N(nt, "ShaderNodeVertexColor", layer_name="mask")
    sc_ = N(nt, "ShaderNodeSeparateColor")
    L(nt, vm.outputs["Color"], sc_.inputs["Color"])
    brk_s = MAPR(nt, NOISE(nt, pos, 0.9, 5.0), 0.3, 0.7, 0.35, 1.0)
    brk_d = MAPR(nt, NOISE(nt, pos, 0.6, 5.0), 0.3, 0.65, 0.25, 1.0)
    cC = MIXC(nt, MATH(nt, "MULTIPLY", MATH(nt, "MULTIPLY", sc_.outputs["Red"], brk_s), 0.9, clamp=True), cB, (0.22, 0.19, 0.115, 1))
    cD = MIXC(nt, MATH(nt, "MULTIPLY", MATH(nt, "MULTIPLY", sc_.outputs["Green"], brk_d), 0.8, clamp=True), cC, (0.12, 0.09, 0.055, 1))
    nsep = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, geo.outputs["Normal"], nsep.inputs[0])
    slope = MAPR(nt, nsep.outputs["Z"], 0.62, 0.84, 1.0, 0.0)
    rockc = RAMP(nt, NOISE(nt, pos, 1.2, 8.0), [(0.3, (0.12, 0.105, 0.085, 1)), (0.7, (0.24, 0.21, 0.17, 1))])
    cE = MIXC(nt, slope, cD, rockc)
    PSET(b, Roughness=0.78, Specular_IOR_Level=0.3)
    L(nt, cE, b.inputs["Base Color"])
    L(nt, BUMP(nt, MATH(nt, "ADD", n1, MATH(nt, "MULTIPLY", slope, 0.6)), 0.4, 0.06), b.inputs["Normal"])
    return True
