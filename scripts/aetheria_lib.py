"""AETHERIA geometry toolkit - procedural bmesh builder (Blender 5.x)."""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler

def _M(c=(0,0,0), rot=(0,0,0), s=(1,1,1)):
    return Matrix.Translation(Vector(c)) @ Euler(rot,'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((s[0],s[1],s[2],1))

class Builder:
    def __init__(self, name, mats):
        self.name=name; self.mats=list(mats); self.bm=bmesh.new()
        self.col=self.bm.loops.layers.color.new('Col')
    def idx(self,m):
        if m not in self.mats: self.mats.append(m)
        return self.mats.index(m)
    def _faces(self, verts):
        fs=set()
        for v in verts: fs.update(v.link_faces)
        return list(fs)
    def _tag(self, verts, m, color=None):
        i=self.idx(m); fs=self._faces(verts)
        for f in fs:
            f.material_index=i
            cc=color if color is not None else (1.0,1.0,1.0,1.0)
            al=cc[3] if len(cc)>3 else 1.0
            for l in f.loops: l[self.col]=(cc[0],cc[1],cc[2],al)
        return fs
    # ---------- primitives ----------
    def box(self,c,s,m,rot=(0,0,0),color=None):
        r=bmesh.ops.create_cube(self.bm,size=1.0,matrix=_M(c,rot,s))
        return self._tag(r['verts'],m,color)
    def cyl(self,c,r1,r2,h,m,seg=16,rot=(0,0,0),base=True,color=None,caps=True):
        off=h/2 if base else 0
        r=bmesh.ops.create_cone(self.bm,cap_ends=caps,cap_tris=False,segments=seg,radius1=r1,radius2=r2,depth=h,
                                matrix=_M(c,rot)@Matrix.Translation((0,0,off)))
        return self._tag(r['verts'],m,color)
    def sphere(self,c,r,m,s=(1,1,1),seg=14,rot=(0,0,0),color=None):
        r_=bmesh.ops.create_uvsphere(self.bm,u_segments=seg,v_segments=max(6,seg//2),radius=r,matrix=_M(c,rot,s))
        return self._tag(r_['verts'],m,color)
    def dome(self,c,r,m,sz=1.0,seg=20,color=None):
        r_=bmesh.ops.create_uvsphere(self.bm,u_segments=seg,v_segments=max(8,seg//2),radius=r,matrix=_M(c,(0,0,0),(1,1,sz)))
        vs=r_['verts']; lo=[v for v in vs if v.co.z<c[2]-1e-4]
        bmesh.ops.delete(self.bm,geom=lo,context='VERTS')
        keep=[v for v in vs if v.is_valid]
        return self._tag(keep,m,color)
    def ico(self,c,r,m,sub=2,s=(1,1,1),rot=(0,0,0),jitter=0.0,color=None,rng=None):
        r_=bmesh.ops.create_icosphere(self.bm,subdivisions=sub,radius=r,matrix=_M(c,rot,s))
        vs=r_['verts']
        if jitter and rng:
            for v in vs:
                v.co+=Vector((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-1,1)))*jitter*r
        return self._tag(vs,m,color)
    def poly(self,pts,faces,m,color=None):
        vs=[self.bm.verts.new(p) for p in pts]
        for f in faces:
            try: self.bm.faces.new([vs[i] for i in f])
            except ValueError: pass
        return self._tag(vs,m,color)
    def prism(self,c,w,d,h,m,rot=(0,0,0),overhang=0.0):
        """gabled roof: ridge along local X. base at z=0 of c."""
        hw=w/2+overhang; hd=d/2+overhang
        P=[(-hw,-hd,0),(hw,-hd,0),(hw,hd,0),(-hw,hd,0),(-hw,0,h),(hw,0,h)]
        mt=_M(c,rot); P=[tuple(mt@Vector(p)) for p in P]
        return self.poly(P,[(0,1,5,4),(2,3,4,5),(0,4,3),(1,2,5),(0,3,2,1)],m)
    def pyramid(self,c,w,d,h,m,rot=(0,0,0)):
        return self.cyl(c,0.5*math.sqrt(2),0.0,h,m,seg=4,rot=rot,color=None) if False else self._pyr(c,w,d,h,m,rot)
    def _pyr(self,c,w,d,h,m,rot):
        mt=_M(c,rot); P=[(-w/2,-d/2,0),(w/2,-d/2,0),(w/2,d/2,0),(-w/2,d/2,0),(0,0,h)]
        P=[tuple(mt@Vector(p)) for p in P]
        return self.poly(P,[(0,4,1),(1,4,2),(2,4,3),(3,4,0),(0,1,2,3)],m)
    def lathe(self,c,profile,m,seg=20,rot=(0,0,0),s=(1,1,1),color=None,cap=True):
        mt=_M(c,rot,s); rings=[]
        for (r,z) in profile:
            if r<1e-5: rings.append([self.bm.verts.new(mt@Vector((0,0,z)))])
            else: rings.append([self.bm.verts.new(mt@Vector((r*math.cos(2*math.pi*k/seg),r*math.sin(2*math.pi*k/seg),z))) for k in range(seg)])
        allv=[v for rg in rings for v in rg]
        for i in range(len(rings)-1):
            a,b=rings[i],rings[i+1]
            for k in range(seg):
                k2=(k+1)%seg
                try:
                    if len(a)==1: self.bm.faces.new((a[0],b[k2],b[k]))
                    elif len(b)==1: self.bm.faces.new((a[k],a[k2],b[0]))
                    else: self.bm.faces.new((a[k],a[k2],b[k2],b[k]))
                except ValueError: pass
        if cap and len(rings[0])>1:
            try: self.bm.faces.new(list(reversed(rings[0])))
            except ValueError: pass
        if cap and len(rings[-1])>1:
            try: self.bm.faces.new(rings[-1])
            except ValueError: pass
        return self._tag(allv,m,color)
    def tube(self,pts,radii,m,seg=8,cap=True,color=None):
        pts=[Vector(p) for p in pts]; n=len(pts)
        if not isinstance(radii,(list,tuple)): radii=[radii]*n
        t0=(pts[1]-pts[0]).normalized(); ref=Vector((0,0,1)) if abs(t0.z)<0.9 else Vector((1,0,0))
        u=t0.cross(ref).normalized(); rings=[]
        for i in range(n):
            if i==0: t=t0
            elif i==n-1: t=(pts[i]-pts[i-1]).normalized()
            else: t=(pts[i+1]-pts[i-1]).normalized()
            u=(u-t*u.dot(t)); u.normalize(); v=t.cross(u)
            rings.append([self.bm.verts.new(pts[i]+(u*math.cos(2*math.pi*k/seg)+v*math.sin(2*math.pi*k/seg))*radii[i]) for k in range(seg)])
        allv=[v for rg in rings for v in rg]
        for i in range(n-1):
            for k in range(seg):
                k2=(k+1)%seg
                try: self.bm.faces.new((rings[i][k],rings[i][k2],rings[i+1][k2],rings[i+1][k]))
                except ValueError: pass
        if cap:
            for rg,rev in ((rings[0],True),(rings[-1],False)):
                try: self.bm.faces.new(list(reversed(rg)) if rev else rg)
                except ValueError: pass
        return self._tag(allv,m,color)
    def strip(self,left,right,m,color=None):
        L=[self.bm.verts.new(p) for p in left]; R=[self.bm.verts.new(p) for p in right]
        for i in range(len(L)-1):
            try: self.bm.faces.new((L[i],L[i+1],R[i+1],R[i]))
            except ValueError: pass
        return self._tag(L+R,m,color)
    def crescent(self,c,R,thick,m,rot=(0,0,0),n=20):
        ri=R*0.80; d=R*0.42
        x=(R*R-ri*ri+d*d)/(2*d); y=math.sqrt(max(R*R-x*x,1e-6))
        a=math.atan2(y,x); phi=math.atan2(y,x-d)
        mt=_M(c,rot); outer=[];inner=[]
        for i in range(n+1):
            t=i/n
            th=a+(2*math.pi-2*a)*t; ph=phi+(2*math.pi-2*phi)*t
            outer.append(mt@Vector((R*math.cos(th),R*math.sin(th),0)))
            inner.append(mt@Vector((d+ri*math.cos(ph),ri*math.sin(ph),0)))
        fr=Vector((0,0,thick)); fr=mt.to_3x3()@fr
        o2=[p+fr for p in outer]; i2=[p+fr for p in inner]
        vs=[]
        A=[self.bm.verts.new(p) for p in outer]; B=[self.bm.verts.new(p) for p in inner]
        C=[self.bm.verts.new(p) for p in o2]; D=[self.bm.verts.new(p) for p in i2]
        for i in range(n):
            for quad in ((A[i],A[i+1],B[i+1],B[i]),(D[i],D[i+1],C[i+1],C[i]),(A[i],C[i],C[i+1],A[i+1]),(B[i+1],D[i+1],D[i],B[i])):
                try: self.bm.faces.new(quad)
                except ValueError: pass
        return self._tag(A+B+C+D,m)
    # ---------- architectural helpers ----------
    def window(self,c,w,h,rot_z,glass,frame,depth=0.5):
        n=Vector((-math.sin(rot_z),math.cos(rot_z),0))  # local +Y rotated
        c=Vector(c)
        self.box(c,(w+0.55,depth*0.6,h+0.5),frame,rot=(0,0,rot_z))
        self.cyl(c+Vector((0,0,h/2)),(w+0.55)/2,(w+0.55)/2,depth*0.6,frame,seg=14,rot=(math.pi/2,0,rot_z),base=False)
        g=c+n*0.18
        self.box(g,(w,depth*0.6,h),glass,rot=(0,0,rot_z))
        self.cyl(g+Vector((0,0,h/2)),w/2,w/2,depth*0.6,glass,seg=14,rot=(math.pi/2,0,rot_z),base=False)
    def crenels(self,c,r,count,size,m,z0=0.0):
        for i in range(count):
            a=2*math.pi*i/count
            self.box((c[0]+r*math.cos(a),c[1]+r*math.sin(a),c[2]+z0+size[2]/2),size,m,rot=(0,0,a+math.pi/2))
    def rail_ring(self,c,r,h,m,posts=16,post_r=0.12):
        for i in range(posts):
            a=2*math.pi*i/posts
            self.cyl((c[0]+r*math.cos(a),c[1]+r*math.sin(a),c[2]),post_r,post_r,h,m,seg=6)
        self.lathe((c[0],c[1],c[2]+h),[(r-0.12,0),(r+0.12,0),(r+0.12,0.16),(r-0.12,0.16)],m,seg=posts*2)
    def build(self,collection,loc=(0,0,0),rot_z=0.0,smooth=True,split_deg=38):
        bm=self.bm
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        me=bpy.data.meshes.new(self.name+'_mesh'); bm.to_mesh(me); bm.free()
        for mn in self.mats: me.materials.append(bpy.data.materials[mn])
        if smooth:
            for p in me.polygons: p.use_smooth=True
        ob=bpy.data.objects.new(self.name,me); ob.location=loc; ob.rotation_euler=(0,0,rot_z)
        collection.objects.link(ob)
        if smooth:
            md=ob.modifiers.new('EdgeSplit','EDGE_SPLIT'); md.use_edge_angle=True; md.split_angle=math.radians(split_deg); md.use_edge_sharp=False
        return ob

def get_collection(name,parent=None):
    c=bpy.data.collections.get(name)
    if not c:
        c=bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c)
    return c

def ground_probe():
    sc=bpy.context.scene; dg=bpy.context.evaluated_depsgraph_get(); T=bpy.data.objects['TERRAIN_Island']
    def ground(x,y,zfrom=80):
        r=sc.ray_cast(dg,(x,y,zfrom),(0,0,-1))
        if r[0] and r[4]==T: return r[1].z
        return None
    def surface(x,y,zfrom=80):
        r=sc.ray_cast(dg,(x,y,zfrom),(0,0,-1))
        return (r[1].z,r[4].name) if r[0] else (None,None)
    return ground,surface


def terrain_ground():
    """Terrain-only height query (BVH) - unaffected by castles/trees standing on it."""
    from mathutils.bvhtree import BVHTree
    dg=bpy.context.evaluated_depsgraph_get(); T=bpy.data.objects['TERRAIN_Island']
    bvh=BVHTree.FromObject(T,dg)
    def ground(x,y,zfrom=120):
        hit=bvh.ray_cast((x,y,zfrom),(0,0,-1))
        return hit[0].z if hit and hit[0] is not None else None
    return ground
