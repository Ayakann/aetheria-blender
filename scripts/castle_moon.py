"""Kingdom of the Moon - Celestial Fortress."""
import bpy, math, random
from mathutils import Vector
import aetheria_lib as L

def dome_profile(R,H,n=14,onion=0.14):
    pts=[]
    for i in range(n+1):
        t=i/n
        r=R*(1+onion*math.sin(math.pi*min(1,t*1.05)))*math.sqrt(max(0.0,1-t**1.7))
        z=H*(t+0.18*t**5)
        pts.append((r,z))
    pts[-1]=(0.0,pts[-1][1]); return pts

def circle_pts(c,R,n=40,tilt=0.0,rotz=0.0):
    out=[]
    for i in range(n+1):
        a=2*math.pi*i/n
        p=Vector((R*math.cos(a),R*math.sin(a),0))
        p=Vector((p.x,p.y*math.cos(tilt),p.y*math.sin(tilt)))
        out.append((c[0]+p.x,c[1]+p.y,c[2]+p.z))
    return out

def minaret(B,cx,cy,h,r,rz,rng):
    S,SV,RF,WN,MG,BN,CR='M_MoonStone','M_Silver','M_MoonRoof','M_WindowCool','M_MoonGlow','M_BannerMoon','M_CrystalBlue'
    prof=[(r*1.7,-4),(r*1.6,0.5),(r*1.15,3),(r,h*0.5),(r*0.92,h*0.74),(r*1.05,h*0.76),(r*0.9,h)]
    B.lathe((cx,cy,0),prof,S,seg=16)
    for zb in (h*0.3,h*0.62):
        B.lathe((cx,cy,zb),[(r*1.12,0),(r*1.22,0.2),(r*1.12,0.45),(r*1.0,0.45)],SV,seg=16,cap=False)
    B.lathe((cx,cy,h*0.76),[(r*1.9,0),(r*2.0,0.3),(r*1.8,0.6),(r*0.9,0.6)],SV,seg=16)
    B.rail_ring((cx,cy,h*0.76+0.6),r*1.85,0.9,SV,posts=12,post_r=0.1)
    B.lathe((cx,cy,h),dome_profile(r*1.25,r*2.4,onion=0.2),RF,seg=16)
    B.cyl((cx,cy,h+r*2.4),0.12,0.05,r*2.2,SV,seg=6)
    B.crescent((cx,cy,h+r*2.4+r*2.3),0.9,0.18,MG,rot=(math.pi/2,0,rz+math.pi/2))
    B.sphere((cx,cy,h+r*2.4+r*2.3+0.3),0.22,'M_Orb',seg=8)
    for zf,cn in ((h*0.2,4),(h*0.42,4),(h*0.64,4)):
        rr=r*1.05 if zf>h*0.35 else r*1.25
        for i in range(cn):
            a=rz+2*math.pi*i/cn+0.4
            B.window((cx+rr*math.cos(a),cy+rr*math.sin(a),zf),0.7,2.4,a-math.pi/2,WN,SV,depth=0.4)

def build(pos, face_to, ground_z):
    rng=random.Random(11)
    mats=['M_MoonStone','M_Silver','M_MoonRoof','M_WindowCool','M_MoonGlow','M_BannerMoon','M_CrystalBlue','M_DarkInterior','M_Orb','M_StonePath']
    B=L.Builder('CASTLE_Moon_CelestialFortress',mats)
    S,SV,RF,WN,MG,BN,CR,DK,OR,SP=mats
    # tiered foundation
    B.lathe((0,0,0),[(0,-12),(16,-12),(20,-5),(21,0.0),(20.2,1.4),(18.4,1.4),(18.4,2.6),(0,2.6)],S,seg=48)
    B.lathe((0,0,1.4),[(20.4,0),(20.4,0.4),(18.4,0.4),(18.4,0)],SV,seg=48,cap=False)
    base=2.6
    # grand central tower
    prof=[(0,base),(9.0,base),(8.4,base+4),(7.6,base+14),(6.8,base+24),(6.2,base+33),(7.0,base+34.5),(5.4,base+36)]
    B.lathe((0,0,0),prof,S,seg=32)
    def tr(z):
        zz=z-base
        return 8.6 if zz<4 else (8.0 if zz<14 else (7.2 if zz<24 else (6.5 if zz<33 else 5.5)))
    for zb in (base+8,base+19,base+29):
        B.lathe((0,0,zb),[(tr(zb)+0.15,0),(tr(zb)+0.4,0.25),(tr(zb)+0.15,0.55),(tr(zb)-0.2,0.55)],SV,seg=32,cap=False)
    for zw,cn,ofs,hw in ((base+4,8,0.0,4.0),(base+14,8,0.39,4.2),(base+24,8,0.0,3.6),(base+31,6,0.2,2.2)):
        for i in range(cn):
            a=2*math.pi*i/cn+ofs; r=tr(zw)+0.05
            B.window((r*math.cos(a),r*math.sin(a),zw),1.5,hw,a-math.pi/2,WN,SV,depth=0.5)
    # drum + great dome
    top=base+36
    B.lathe((0,0,top),[(5.6,0),(5.8,2.6),(6.4,3.0),(6.4,3.4),(5.4,3.4)],S,seg=32)
    for i in range(8):
        a=2*math.pi*i/8
        B.window((5.85*math.cos(a),5.85*math.sin(a),top+0.4),1.0,1.9,a-math.pi/2,WN,SV,depth=0.4)
    B.lathe((0,0,top+3.4),dome_profile(6.3,10.5,n=18,onion=0.12),RF,seg=32)
    B.cyl((0,0,top+3.4+10.5),0.28,0.1,6.5,SV,seg=8)
    zc=top+3.4+10.5+6.5
    B.crescent((0,0,zc+1.6),2.4,0.45,MG,rot=(math.pi/2,0,0))
    B.sphere((0,0,zc+1.8),0.5,OR,seg=10)
    # halo rings with orbs
    hz=top+9.5
    B.tube(circle_pts((0,0,hz),11.5,56,tilt=0.0),[0.28]*57,MG,seg=8,cap=False)
    B.tube(circle_pts((0,0,hz),12.8,56,tilt=0.42),[0.18]*57,MG,seg=8,cap=False)
    for i in range(12):
        a=2*math.pi*i/12
        B.sphere((11.5*math.cos(a),11.5*math.sin(a),hz),0.55,OR,seg=8)
    # octagonal curtain wall with towers
    wr=17.2
    B.lathe((0,0,1.4),[(wr-1.6,0),(wr,0),(wr,7.4),(wr-0.8,7.4),(wr-0.8,7.9),(wr-1.6,7.9),(wr-1.6,0)],S,seg=8,rot=(0,0,math.radians(22.5)),cap=False)
    # crenels along octagon edges
    verts=[(wr*math.cos(math.radians(22.5+45*k)),wr*math.sin(math.radians(22.5+45*k))) for k in range(8)]
    # minarets at vertices (wr is the vertex radius for seg=8 lathe)
    mh=[34,40,36,42,34,40,36,42]
    for k,(vx,vy) in enumerate(verts):
        minaret(B,vx,vy,mh[k],1.75,math.radians(22.5+45*k),rng)
    for k in range(8):
        (x1,y1),(x2,y2)=verts[k],verts[(k+1)%8]
        ang=math.atan2(y2-y1,x2-x1)
        for j in range(1,8):
            t=j/8; px,py=x1+(x2-x1)*t,y1+(y2-y1)*t
            B.box((px,py,1.4+7.4+0.5),(1.1,0.8,1.0),S,rot=(0,0,ang))
    # four domed pavilions inside
    for a_d in (45,135,225,315):
        a=math.radians(a_d); cx,cy=10.5*math.cos(a),10.5*math.sin(a)
        B.lathe((cx,cy,base),[(0,0),(3.7,0),(3.4,10.5),(3.8,11)],S,seg=18)
        B.lathe((cx,cy,base+11),dome_profile(4.1,5.2,onion=0.18),RF,seg=18)
        B.cyl((cx,cy,base+16.2),0.1,0.04,3.0,SV,seg=6)
        B.sphere((cx,cy,base+19.4),0.28,OR,seg=8)
        for i in range(5):
            aa=a+math.pi*0.5*0+2*math.pi*i/5
            B.window((cx+3.45*math.cos(aa),cy+3.45*math.sin(aa),base+4.2),1.0,3.4,aa-math.pi/2,WN,SV,depth=0.4)
    # two great halls with barrel roofs (left / right of tower)
    for sx in (-1,1):
        hx=sx*12.2; hy=-2.0
        B.box((hx,hy,base+5.0),(11,9,10),S)
        B.cyl((hx,hy,base+10.0),4.6,4.6,11.6,RF,seg=20,rot=(0,math.pi/2,0),base=False)
        for k in range(-2,3):
            B.window((hx+k*2.0,hy-4.55,base+4.5),1.0,3.8,math.pi,WN,SV,depth=0.4)
    # front gatehouse with moon-gate
    gy=-wr*math.cos(math.radians(22.5))-0.8
    B.box((0,gy,base+5.6),(13,5.4,11.2),S)
    for sx in (-1,1):
        B.lathe((sx*6.6,gy,base),[(2.1,-3),(2.0,0),(1.7,13),(2.0,13.3)],S,seg=14)
        B.lathe((sx*6.6,gy,base+13.3),dome_profile(2.3,4.4,onion=0.2),RF,seg=14)
        B.cyl((sx*6.6,gy,base+17.7),0.08,0.04,2.0,SV,seg=6); B.sphere((sx*6.6,gy,base+19.9),0.25,OR,seg=8)
    B.cyl((0,gy-2.75,base+5.2),3.3,3.3,0.6,DK,seg=32,rot=(math.pi/2,0,0),base=False)
    B.tube([(3.55*math.cos(2*math.pi*i/40),gy-3.0,base+5.2+3.55*math.sin(2*math.pi*i/40)) for i in range(41)],[0.32]*41,SV,seg=8,cap=False)
    B.tube([(3.0*math.cos(2*math.pi*i/40),gy-3.0,base+5.2+3.0*math.sin(2*math.pi*i/40)) for i in range(41)],[0.12]*41,MG,seg=6,cap=False)
    B.box((0,gy-2.95,base+0.9),(2.6,0.3,1.8),SP)
    B.crescent((0,gy-2.9,base+10.4),1.3,0.3,MG,rot=(math.pi/2,0,0))
    B.box((0,gy,base+11.5),(14,6.2,0.8),SV)
    B.crenels((0,gy,base+12.0),0.0,1,(0.1,0.1,0.1),S)
    for k in range(-5,6):
        B.box((k*1.25,gy,base+12.3),(0.9,5.6,0.9),S) if k%2==0 else None
    for sx in (-1,1):
        B.box((sx*4.9,gy-2.85,base+7.8),(1.2,0.08,4.4),BN)
    # front stairs with balustrade
    for i in range(4):
        B.box((0,gy-3.6-i*1.0,base-0.15*i-0.25),(10+i*0.7,1.05,0.55),S)
    for sx in (-1,1):
        for i in range(0,4,2):
            B.cyl((sx*(5.2+i*0.35),gy-3.6-i*1.0,base-0.15*i+0.05),0.14,0.1,1.1,SV,seg=6)
        B.box((sx*(5.2+1*0.35),gy-3.6-1.5,base+0.9),(0.25,4.4,0.25),SV)
    # floating crystals (hero accents) and ground shards
    for i in range(9):
        a=2*math.pi*i/9+0.3; rr=rng.uniform(21,26); zz=rng.uniform(24,48); s=rng.uniform(1.4,2.6)
        B.cyl((rr*math.cos(a),rr*math.sin(a),zz),0.55*s/2,0.0,s*1.5,CR,seg=6,rot=(0.2,0.2,a)); B.cyl((rr*math.cos(a),rr*math.sin(a),zz),0.55*s/2,0.0,-s*1.1,CR,seg=6,rot=(0.2,0.2,a))
    for i in range(10):
        a=rng.uniform(0,6.28); rr=rng.uniform(19,21.5)
        for k in range(rng.randint(2,4)):
            s=rng.uniform(1.4,3.4)
            B.cyl((rr*math.cos(a)+rng.uniform(-1,1),rr*math.sin(a)+rng.uniform(-1,1),1.0),s*0.2,0.0,s,CR,seg=5,rot=(rng.uniform(-.3,.3),rng.uniform(-.3,.3),0))
    dx,dy=face_to[0]-pos[0],face_to[1]-pos[1]
    rz=math.atan2(dx,-dy)
    col=L.get_collection('CASTLE_MOON')
    return B.build(col,loc=(pos[0],pos[1],ground_z),rot_z=rz)
