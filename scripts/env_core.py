"""AETHERIA environment part A - plaza, bridges, paths."""
import bpy, math, random
from mathutils import Vector
import aetheria_lib as L

TREE=(0.0,12.0)
KINGDOMS={'SUN':(-44.0,-3.0),'FOREST':(46.0,8.0),'MOON':(0.0,54.0)}

def plaza(ground):
    col=L.get_collection('ENVIRONMENT')
    B=L.Builder('ENV_Plaza',['M_StonePath','M_MoonStone','M_Silver','M_Gold','M_ForestGlow','M_MoonGlow','M_Lantern','M_Cobble','M_SunPlinth'])
    P,MS,SV,GD,FG,MG,LN,CB,SP=B.mats
    z=4.35
    B.lathe((0,0,0),[(0,1.0),(9.9,1.0),(9.9,z-0.35),(9.5,z-0.35),(9.5,z),(0,z)],CB,seg=48)
    B.lathe((0,0,z),[(9.0,0),(9.9,0),(9.9,0.28),(9.0,0.28)],MS,seg=48,cap=False)
    B.lathe((0,0,z),[(5.6,0.02),(5.9,0.02),(5.9,0.06),(5.6,0.06)],SV,seg=48,cap=False)
    for k in range(8):
        a=math.pi*k/8*2+0.2
        B.box((4.2*math.cos(a),4.2*math.sin(a),z+0.04),(3.6,0.14,0.06),SV,rot=(0,0,a))
    for k in range(8):
        a=2*math.pi*k/8+0.39; r=8.4
        B.cyl((r*math.cos(a),r*math.sin(a),z),0.14,0.1,2.1,SV,seg=6); B.sphere((r*math.cos(a),r*math.sin(a),z+2.3),0.34,LN,seg=8)
    # three kingdom obelisks (sun / forest / moon) aimed at their kingdoms
    for key,m_glow,col_ in (('SUN',GD,'gold'),('FOREST',FG,'g'),('MOON',MG,'b')):
        kx,ky=KINGDOMS[key]; a=math.atan2(ky-TREE[1],kx-TREE[0]); r=8.0
        c=(r*math.cos(a),r*math.sin(a),z)
        B.lathe(c,[(0,0),(1.05,0),(0.95,0.5),(0.55,0.7),(0.4,3.4),(0.6,3.6)],MS,seg=8)
        B.cyl((c[0],c[1],c[2]+4.4),0.0,0.62,0.001,m_glow,seg=4)
        B.cyl((c[0],c[1],c[2]+3.8),0.6,0.0,1.7,m_glow,seg=4); B.cyl((c[0],c[1],c[2]+3.8),0.0,0.6,-1.2,m_glow,seg=4) if False else None
        B.cyl((c[0],c[1],c[2]+3.8),0.6,0.0,-1.2,m_glow,seg=4)
    return B.build(col,loc=(TREE[0],TREE[1],0),rot_z=0)

def bridge(name,p0,p1,width=5.0,arch=2.3,ground=None):
    """Elegant arched stone bridge between two 3D points."""
    col=L.get_collection('ENVIRONMENT')
    B=L.Builder(name,['M_Cobble','M_MoonStone','M_Silver','M_Lantern','M_ForestStone'])
    D,S,SV,LN,FS=B.mats
    p0=Vector(p0); p1=Vector(p1); v=p1-p0; Ln=Vector((v.x,v.y,0)).length; yaw=math.atan2(v.y,v.x)
    lat=Vector((-math.sin(yaw),math.cos(yaw),0)); n=14
    def P(t): return Vector((p0.x+v.x*t,p0.y+v.y*t,p0.z+v.z*t+arch*math.sin(math.pi*t)))
    for i in range(n):
        a=P(i/n); b=P((i+1)/n); mid=(a+b)/2; dv=b-a
        pitch=math.atan2(dv.z,Vector((dv.x,dv.y,0)).length); seg=dv.length*1.03
        rot=(0,-pitch,yaw)
        B.box(mid,(seg,width,0.55),D,rot=rot)
        B.box(mid-Vector((0,0,0.5)),(seg,width-1.0,0.7),S,rot=rot)
        for sgn in (-1,1):
            q=mid+lat*(sgn*(width/2-0.15))+Vector((0,0,0.72))
            B.box(q,(seg,0.3,0.9),S,rot=rot)
            B.box(q+Vector((0,0,0.52)),(seg,0.42,0.14),SV,rot=rot)
            if i%3==0:
                B.cyl(q-Vector((0,0,0.5)),0.22,0.22,1.9,S,seg=8)
    for sgn in (-1,1):
        for t in (0.0,1.0):
            q=P(t)+lat*(sgn*(width/2-0.15))
            B.cyl(q-Vector((0,0,0.2)),0.3,0.24,2.5,S,seg=8); B.sphere(q+Vector((0,0,2.5)),0.36,LN,seg=8)
    # arch below deck
    pts=[P(i/12)-Vector((0,0,0.9+0.0)) for i in range(13)]
    low=[Vector((q.x,q.y,q.z-arch*0.55*math.sin(math.pi*i/12))) for i,q in enumerate(pts)]
    for sgn in (-1,1):
        B.tube([q+lat*(sgn*(width/2-0.6)) for q in low],[0.55]*13,FS,seg=8)
    for t in (0.0,1.0):
        q=P(t)
        B.box(q-Vector((0,0,1.6)),(2.0,width,3.0),FS,rot=(0,0,yaw))
    return B.build(col,loc=(0,0,0),rot_z=0)

def path(name,pts2d,width,ground,lift=0.07):
    col=L.get_collection('ENVIRONMENT')
    B=L.Builder(name,['M_StonePath','M_MoonStone'])
    left=[];right=[];n=len(pts2d)
    for i,(x,y) in enumerate(pts2d):
        a=pts2d[max(i-1,0)]; b=pts2d[min(i+1,n-1)]
        t=Vector((b[0]-a[0],b[1]-a[1],0)).normalized(); nx,ny=-t.y,t.x
        for sgn,arr in ((-1,left),(1,right)):
            px,py=x+nx*width/2*sgn,y+ny*width/2*sgn
            gz=ground(px,py)
            arr.append((px,py,(gz if gz is not None else 3.0)+lift))
    B.strip(left,right,'M_StonePath')
    return B.build(col,loc=(0,0,0),rot_z=0,smooth=False)
