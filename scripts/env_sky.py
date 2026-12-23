"""AETHERIA environment part B - waterfalls, clouds, floating rocks and shrine isle."""
import bpy, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import aetheria_lib as L
import env_core

CENTER=(0.0,12.0)

def rim_bvh():
    dg=bpy.context.evaluated_depsgraph_get(); T=bpy.data.objects['TERRAIN_Island']
    return BVHTree.FromObject(T,dg)

def waterfalls():
    bvh=rim_bvh(); col=L.get_collection('ENVIRONMENT')
    B=L.Builder('ENV_Waterfalls',['M_Waterfall','M_Cloud'])
    exits=[(40,-56,-0.6),(-26,-69,-2.2),(-53,55,-0.6),(59,45,-2.1)]
    rng=random.Random(5); info=[]
    for ex,ey,ez in exits:
        rad=Vector((ex-CENTER[0],ey-CENTER[1],0)).normalized(); tan=Vector((-rad.y,rad.x,0))
        zl=[ez+0.4]+[ez-2-3.2*i**1.35 for i in range(0,17)]
        left=[];right=[];prev=None
        for i,z in enumerate(zl):
            # find cliff rim at this height along the radial line
            org=Vector((CENTER[0]+rad.x*150,CENTER[1]+rad.y*150,z)); h=bvh.ray_cast(org,(-rad.x,-rad.y,0))
            if h[0] is not None:
                rp=Vector((h[0].x,h[0].y))+Vector((rad.x,rad.y))*0.7
                px,py=rp.x,rp.y; prev=(px,py)
            else:
                # beyond island bottom: free fall, drift slightly outward
                px,py=(prev[0]+rad.x*0.25*(i-9),prev[1]+rad.y*0.25*(i-9)) if prev else (ex,ey)
            w=1.7+0.12*i
            left.append((px+tan.x*w,py+tan.y*w,z)); right.append((px-tan.x*w,py-tan.y*w,z))
        B.strip(left,right,'M_Waterfall')
        bz=zl[-1]; b=left[-1]
        for k in range(9):
            B.ico((b[0]+rng.uniform(-6,6),b[1]+rng.uniform(-6,6),bz-rng.uniform(0,8)),rng.uniform(5,10),'M_Cloud',sub=2,s=(1.3,1.3,0.7),jitter=0.2,rng=rng)
        info.append((ex,ey,round(bz,1)))
    return B.build(col,loc=(0,0,0),smooth=True),info

def cloud_layer(name,n,zr,rmin,rmax,size,seed,flat=0.5):
    rng=random.Random(seed); col=L.get_collection('CLOUDS')
    B=L.Builder(name,['M_Cloud'])
    for i in range(n):
        a=rng.uniform(0,2*math.pi); r=rng.uniform(rmin,rmax); cx,cy,cz=CENTER[0]+r*math.cos(a),CENTER[1]+r*math.sin(a),rng.uniform(*zr)
        for k in range(rng.randint(5,9)):
            R=rng.uniform(*size)
            B.ico((cx+rng.uniform(-1.4,1.4)*size[1],cy+rng.uniform(-1.4,1.4)*size[1],cz+rng.uniform(-0.2,0.5)*R*flat*2),R,'M_Cloud',sub=2,s=(1.4,1.2,flat),jitter=0.22,rng=rng)
    return B.build(col,loc=(0,0,0),smooth=True)

def rock(B,c,R,rng,mat='M_RockCliff',moss=True):
    prof=[(0,0.25*R),(R*0.8,0.22*R),(R,0.0),(R*0.9,-0.35*R),(R*0.65,-0.9*R),(R*0.4,-1.5*R),(R*0.18,-2.1*R),(0,-2.6*R)]
    fs=B.lathe(c,prof,mat,seg=16,cap=False)
    vs={v for f in fs for v in f.verts}
    for v in vs:
        v.co+=Vector((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-1,1)))*0.13*R
    if moss:
        B.lathe((c[0],c[1],c[2]+0.2*R),[(0,0.09*R),(R*0.86,0.06*R),(R*0.99,-0.03*R),(R*0.92,-0.12*R),(0,-0.06*R)],'M_Moss',seg=16,cap=False)
        for k in range(rng.randint(2,4)):
            a=rng.uniform(0,6.28); rr=rng.uniform(0,R*0.7)
            B.ico((c[0]+rr*math.cos(a),c[1]+rr*math.sin(a),c[2]+0.28*R),R*rng.uniform(0.12,0.25),'M_Foliage',sub=1,s=(1,1,0.7),jitter=0.2,rng=rng,color=(0.07,0.38+rng.random()*0.2,0.1))
    for k in range(rng.randint(3,6)):   # hanging roots
        a=rng.uniform(0,6.28); rr=R*rng.uniform(0.2,0.7); top=c[2]-0.25*R
        P=[(c[0]+rr*math.cos(a)*(1-0.2*j/5),c[1]+rr*math.sin(a)*(1-0.2*j/5),top-j*R*0.35) for j in range(6)]
        B.tube(P,[0.28*(1-j/7) for j in range(6)],'M_TreeBark',seg=5)

def floating_rocks():
    rng=random.Random(33); col=L.get_collection('FLOATING_ROCKS')
    B=L.Builder('ENV_FloatingRocks',['M_RockCliff','M_Moss','M_Foliage','M_TreeBark','M_Crystal','M_CrystalBlue','M_MoonStone','M_TreeLeaves'])
    spots=[(-105,-55,22,15),(-125,35,48,11),(-60,115,30,13),(70,105,52,10),(120,-70,10,14),(-20,-120,38,12),(150,60,60,9),(-150,-20,-10,10),(25,150,18,8),(-95,90,70,7),(135,-5,34,7)]
    for x,y,z,R in spots:
        rock(B,(x,y,z),R,rng)
        for k in range(rng.randint(1,3)):
            a=rng.uniform(0,6.28); rr=rng.uniform(0,R*0.6); s=rng.uniform(2,R*0.5)
            m='M_Crystal' if rng.random()<0.5 else 'M_CrystalBlue'
            B.cyl((x+rr*math.cos(a),y+rr*math.sin(a),z+0.2*R),s*0.18,0.0,s,m,seg=6,rot=(rng.uniform(-.3,.3),rng.uniform(-.3,.3),0))
        if R>=11:   # a tiny tree on bigger rocks
            tx,ty=x+R*0.2,y+R*0.1
            B.tube([(tx,ty,z+0.2*R),(tx+0.4,ty,z+0.2*R+R*0.35),(tx,ty+0.3,z+0.2*R+R*0.7)],[0.5,0.35,0.22],'M_TreeBark',seg=6)
            for k in range(3):
                c_=(0.04,0.35+rng.random()*0.2,0.1)
                B.ico((tx+rng.uniform(-1.5,1.5),ty+rng.uniform(-1.5,1.5),z+0.2*R+R*0.75+rng.uniform(0,1.5)),R*0.28,'M_TreeLeaves',sub=2,s=(1,1,0.8),jitter=0.15,rng=rng,color=(c_[0],c_[1],c_[2],0.0))
    return B.build(col,loc=(0,0,0),smooth=True)

def shrine_isle(bvh):
    rng=random.Random(44); col=L.get_collection('FLOATING_ROCKS')
    cx,cy,cz,R=108,10,3.0,14
    B=L.Builder('ENV_ShrineIsle',['M_RockCliff','M_Moss','M_Foliage','M_TreeBark','M_Crystal','M_CrystalBlue','M_MoonStone','M_MoonRoof','M_Silver','M_TreeLeaves','M_MoonGlow','M_Lantern'])
    rock(B,(cx,cy,cz),R,rng,moss=True)
    # small moonlit pavilion
    for k in range(6):
        a=2*math.pi*k/6
        B.cyl((cx+4.2*math.cos(a),cy+4.2*math.sin(a),cz+0.5),0.36,0.3,5.0,'M_MoonStone',seg=10)
    B.cyl((cx,cy,cz+0.4),4.8,4.8,0.5,'M_MoonStone',seg=24)
    B.lathe((cx,cy,cz+5.6),[(5.2,0),(5.3,0.4),(4.9,0.8),(0,3.2)],'M_MoonRoof',seg=18)
    B.cyl((cx,cy,cz+0.9),0.0,0.9,0.001,'M_CrystalBlue',seg=6)
    B.cyl((cx,cy,cz+0.9),0.7,0.0,2.8,'M_CrystalBlue',seg=6); B.cyl((cx,cy,cz+0.9),0.7,0.0,-1.0,'M_CrystalBlue',seg=6) if False else None
    B.sphere((cx,cy,cz+4.0),0.35,'M_MoonGlow',seg=8)
    for tx,ty in ((cx-7,cy+4),(cx+6,cy-6)):
        B.tube([(tx,ty,cz+0.4),(tx+0.5,ty,cz+3),(tx,ty+0.4,cz+6)],[0.55,0.4,0.25],'M_TreeBark',seg=7)
        for k in range(4):
            c_=(0.04,0.35+rng.random()*0.2,0.12)
            B.ico((tx+rng.uniform(-1.8,1.8),ty+rng.uniform(-1.8,1.8),cz+6.0+rng.uniform(0,2)),3.2,'M_TreeLeaves',sub=2,s=(1,1,0.8),jitter=0.15,rng=rng,color=(c_[0],c_[1],c_[2],0.0))
    ob=B.build(col,loc=(0,0,0),smooth=True)
    # bridge from east rim
    h=bvh.ray_cast((150,cy,cz),(-1,0,0))
    x0=h[0].x-1.5 if h[0] else 68.0
    z0=(h[0].z if h[0] else 3.0)
    br=env_core.bridge('ENV_Bridge_ShrineIsle',(x0,cy,max(z0,3.0)),(cx-R*0.95,cy,cz+0.3),width=4.2,arch=3.4)
    return ob,br,(x0,z0)


def cloud_puffy(name,n,zr,rmin,rmax,size,seed,cams,flat=0.55,blobs=(8,13),sub=3,avoid_foreground=True):
    """Soft cumulus clusters; clusters standing between a render camera and the island are rejected."""
    from bpy_extras.object_utils import world_to_camera_view
    rng=random.Random(seed); col=L.get_collection('CLOUDS'); sc=bpy.context.scene
    B=L.Builder(name,['M_Cloud']); made=0; tries=0; ctr=Vector((-4,10,0))
    while made<n and tries<4000:
        tries+=1
        a=rng.uniform(0,2*math.pi); r=rng.uniform(rmin,rmax); c=Vector((CENTER[0]+r*math.cos(a),CENTER[1]+r*math.sin(a),rng.uniform(*zr)))
        bad=False
        for cam in cams:
            v=world_to_camera_view(sc,cam,c)
            if avoid_foreground and v.z>0 and -0.15<v.x<1.15 and -0.15<v.y<1.15 and (c-cam.location).length<(ctr-cam.location).length+30: bad=True;break
        if bad: continue
        made+=1
        big=rng.uniform(*size)
        for k in range(rng.randint(*blobs)):
            R=big*rng.uniform(0.45,1.0)
            off=Vector((rng.uniform(-1.6,1.6)*big,rng.uniform(-1.1,1.1)*big,rng.uniform(0,0.6)*big*flat*(1-abs(rng.uniform(-1,1))*0.5)))
            B.ico(c+off,R,'M_Cloud',sub=sub,s=(1.35,1.15,flat+rng.uniform(-0.1,0.15)),jitter=0.05,rng=rng)
    ob=B.build(col,loc=(0,0,0),smooth=True); ob.modifiers.clear(); return ob,made
