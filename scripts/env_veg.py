"""AETHERIA environment part C - vegetation, rocks, crystals, night fireflies."""
import bpy, math, random
from mathutils import Vector, kdtree
import aetheria_lib as L

ZONES=[((-44,-3),26),((46,8),22),((0,54),24),((0,12),23)]
def make_valid(ground):
    kd=kdtree.KDTree(sum(len(o.data.vertices) for o in bpy.data.objects if o.name.startswith('WATER')))
    i=0
    for o in bpy.data.objects:
        if o.name.startswith('WATER'):
            for v in o.data.vertices:
                kd.insert(o.matrix_world@v.co,i); i+=1
    kd.balance()
    def ok(x,y,margin=1.0):
        for (cx,cy),r in ZONES:
            if (x-cx)**2+(y-cy)**2<(r*margin)**2: return None
        if 48<x<90 and -31<y<-21: return None   # shrine-isle bridge corridor
        z=ground(x,y)
        if z is None or z<2.0 or z>10: return None
        for dx,dy in ((4,0),(-4,0),(0,4),(0,-4)):
            if ground(x+dx,y+dy) is None: return None
        if kd.find((x,y,2.0))[2]<5.0: return None
        return z
    return ok

def gcol(rng,base=(0.05,0.42,0.1),var=0.18):
    return (base[0]+rng.random()*var*0.5,base[1]+rng.random()*var,base[2]+rng.random()*var*0.5)

def scatter(ok,n,rng,bias=None,tries=40000):
    pts=[]
    while len(pts)<n and tries>0:
        tries-=1
        x,y=rng.uniform(-78,76),rng.uniform(-72,80)
        z=ok(x,y)
        if z is None: continue
        if bias:
            p=bias(x,y)
            if rng.random()>p: continue
        if all((x-a)**2+(y-b)**2>6.0 for a,b,_ in pts[-40:]): pts.append((x,y,z))
    return pts

def build_all(ground):
    ok=make_valid(ground); col=L.get_collection('VEGETATION')
    rng=random.Random(2024); out={}
    near=lambda x,y,c,r: max(0.0,1-math.hypot(x-c[0],y-c[1])/r)
    forest_bias=lambda x,y: 0.18+0.9*near(x,y,(46,8),60)+0.35*near(x,y,(-20,-50),40)
    # trees
    B=L.Builder('VEG_Trees',['M_TreeBark','M_TreeLeaves','M_Foliage'])
    for x,y,z in scatter(ok,95,rng,forest_bias):
        s=rng.uniform(0.9,1.7)
        if rng.random()<0.6:
            h=rng.uniform(3.5,6.0)*s
            B.tube([(x,y,z-0.3),(x+rng.uniform(-.3,.3),y+rng.uniform(-.3,.3),z+h*0.5),(x,y,z+h)],[0.42*s,0.3*s,0.18*s],'M_TreeBark',seg=6)
            c=gcol(rng,(0.03,0.36,0.09))
            for k in range(rng.randint(2,4)):
                B.ico((x+rng.uniform(-1,1)*s,y+rng.uniform(-1,1)*s,z+h+rng.uniform(-0.2,1.4)*s),rng.uniform(1.8,3.0)*s,'M_TreeLeaves',sub=2,s=(1,1,0.8),jitter=0.18,rng=rng,color=(c[0],c[1],c[2],0.0))
        else:
            h=rng.uniform(7,12)*s*0.8
            B.cyl((x,y,z-0.3),0.3*s,0.22*s,h*0.3,'M_TreeBark',seg=6)
            c=gcol(rng,(0.02,0.25,0.08),0.12)
            for k in range(4):
                B.lathe((x,y,z+h*0.15+k*h*0.2),[(0,0),(2.5*s*(1-k*0.2),0),(0.2,h*0.34)],'M_Foliage',seg=9,color=c+(1.0,))
    out['trees']=B.build(col,smooth=True).name
    # bushes
    B=L.Builder('VEG_Bushes',['M_Foliage','M_Ivy'])
    for x,y,z in scatter(ok,130,rng,lambda x,y:0.8):
        c=gcol(rng,(0.05,0.4,0.1))
        for k in range(rng.randint(2,3)):
            B.ico((x+rng.uniform(-.7,.7),y+rng.uniform(-.7,.7),z+0.35),rng.uniform(0.6,1.2),'M_Foliage',sub=1,s=(1,1,0.75),jitter=0.2,rng=rng,color=c)
    out['bushes']=B.build(col,smooth=True).name
    # flowers
    B=L.Builder('VEG_Flowers',['M_Ivy','M_FlowerPink','M_FlowerWhite','M_FlowerGold','M_FlowerViolet'])
    fm=B.mats[1:]
    for x,y,z in scatter(ok,42,rng,lambda x,y:0.7+0.3*near(x,y,(-44,-3),50)):
        m=rng.choice(fm)
        for k in range(rng.randint(5,10)):
            fx,fy=x+rng.uniform(-1.8,1.8),y+rng.uniform(-1.8,1.8); fz=ground(fx,fy)
            if fz is None: continue
            h=rng.uniform(0.35,0.7)
            B.cyl((fx,fy,fz-0.05),0.025,0.02,h,'M_Ivy',seg=3,color=(0.08,0.4,0.1))
            B.sphere((fx,fy,fz+h),rng.uniform(0.09,0.15),m,s=(1,1,0.6),seg=6)
    out['flowers']=B.build(col,smooth=False).name
    # grass tufts
    B=L.Builder('VEG_Grass',['M_Grass_Blades'])
    for x,y,z in scatter(ok,300,rng,lambda x,y:0.9,tries=60000):
        c=gcol(rng,(0.07,0.45,0.1),0.2)
        for k in range(6):
            a=rng.uniform(0,6.28); r=rng.uniform(0,0.5); h=rng.uniform(0.6,1.3)
            B.cyl((x+r*math.cos(a),y+r*math.sin(a),z-0.05),0.1,0.0,h,'M_Grass_Blades',seg=3,rot=(rng.uniform(-.3,.3),rng.uniform(-.3,.3),0),color=c+(1.0,),caps=False)
    out['grass']=B.build(col,smooth=False).name
    # rocks + crystals
    B=L.Builder('VEG_RocksCrystals',['M_RockVeg','M_Moss','M_Crystal','M_CrystalBlue'])
    for x,y,z in scatter(ok,55,rng,lambda x,y:0.8):
        r=rng.uniform(0.5,1.6)
        B.ico((x,y,z+r*0.25),r,'M_RockVeg',sub=1,s=(1.2,1,0.6),jitter=0.25,rng=rng,rot=(0,0,rng.uniform(0,6)))
        if rng.random()<0.5: B.ico((x,y,z+r*0.55),r*0.55,'M_Moss',sub=1,s=(1.2,1,0.3),jitter=0.15,rng=rng)
    for x,y,z in scatter(ok,12,rng,lambda x,y:0.5+0.5*(math.hypot(x,y-10)>50)):
        for k in range(rng.randint(3,6)):
            s=rng.uniform(1.0,3.2); m='M_Crystal' if rng.random()<0.55 else 'M_CrystalBlue'
            B.cyl((x+rng.uniform(-1,1),y+rng.uniform(-1,1),z-0.1),s*0.18,0.0,s,m,seg=6,rot=(rng.uniform(-.35,.35),rng.uniform(-.35,.35),0))
    out['rocks']=B.build(col,smooth=True).name
    return out

def fireflies():
    rng=random.Random(99); col=L.get_collection('FX_NIGHT')
    B=L.Builder('FX_Fireflies',['M_Firefly'])
    def around(c,rmax,zr,n):
        for i in range(n):
            a=rng.uniform(0,6.28); r=rmax*math.sqrt(rng.random())
            B.sphere((c[0]+r*math.cos(a),c[1]+r*math.sin(a),rng.uniform(*zr)),rng.uniform(0.12,0.26),'M_Firefly',seg=6)
    around((0,12),32,(8,55),90)
    around((46,8),24,(5,28),50)
    around((-44,-3),24,(5,30),40)
    around((0,54),22,(12,45),40)
    ob=B.build(col,smooth=False)
    return ob
