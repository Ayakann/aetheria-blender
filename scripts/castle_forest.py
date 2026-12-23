"""Kingdom of the Forest - Verdant Keep."""
import bpy, math, random
from mathutils import Vector
import aetheria_lib as L

def leaf_profile(R,H,n=16,belly=0.32,tip=0.0):
    pts=[]
    for i in range(n+1):
        t=i/n
        r=R*(1+belly*math.sin(math.pi*min(1,t*1.1)))*(1-t)**0.9
        pts.append((max(r,0.0),H*t))
    pts[-1]=(0.0,H*1.04)
    return pts

def build(pos, face_to, ground_z):
    rng=random.Random(7)
    B=L.Builder('CASTLE_Forest_VerdantKeep',['M_ForestStone','M_ForestRoof','M_Moss','M_WindowForest','M_ForestGlow','M_TreeBark','M_Ivy','M_Wood','M_DarkInterior','M_Lantern','M_BannerForest','M_Bronze','M_StonePath'])
    S,RF,MO,WN,GL,BK,IV,WD,DK,LN,BN,BZ,SP='M_ForestStone','M_ForestRoof','M_Moss','M_WindowForest','M_ForestGlow','M_TreeBark','M_Ivy','M_Wood','M_DarkInterior','M_Lantern','M_BannerForest','M_Bronze','M_StonePath'
    z0=0.0
    # terrace / foundation
    B.lathe((0,0,0),[(0,-9),(15,-9),(19,-4),(21.5,-1),(21.2,1.0),(20.0,1.3),(0,1.3)],S,seg=40)
    B.lathe((0,0,1.3),[(19.6,0),(20.4,0),(20.4,0.5),(19.6,0.5),(19.6,0)],MO,seg=40,cap=False)
    # central keep
    keep=[(0,1.2),(8.0,1.2),(7.6,5),(7.0,11),(6.2,15),(7.0,17),(5.6,19.5),(5.2,25),(4.6,28)]
    B.lathe((0,0,0),keep,S,seg=24)
    kr=lambda z: 7.6 if z<5 else (7.0 if z<12 else (6.2 if z<16 else (5.5 if z<24 else 4.8)))
    for zb,rb in ((8,7.4),(15.5,6.3),(22,5.4)):
        B.lathe((0,0,zb),[(rb+0.25,0),(rb+0.45,0.3),(rb+0.25,0.6),(rb,0.6)],MO,seg=24,cap=False)
    for zw,cnt,hw in ((6.5,6,3.2),(12,6,3.4),(21,5,3.0),(26,4,2.2)):
        for i in range(cnt):
            a=2*math.pi*i/cnt+(0.3 if zw in (12,26) else 0.0)
            r=kr(zw)+0.1
            B.window((r*math.cos(a),r*math.sin(a),zw),1.4,hw,a-math.pi/2,WN,S)
    # balcony ring on keep
    B.lathe((0,0,17.2),[(6.0,0),(8.6,0),(8.8,0.35),(6.0,0.35)],S,seg=24)
    B.rail_ring((0,0,17.55),8.5,1.1,S,posts=24)
    # keep roof (grand leaf spire) + crown
    B.lathe((0,0,28.0),leaf_profile(5.9,17.5,belly=0.38),RF,seg=24)
    B.cyl((0,0,45.0),0.18,0.1,5.0,BZ,seg=8)
    B.cyl((0,0,49.5),0.0,0.9,0.001,GL,seg=4)
    B.cyl((0,0,46.0),0.9,0.0,3.6,GL,seg=4); B.cyl((0,0,46.0),0.0,0.9,-3.6,GL,seg=4)
    for i in range(10):
        a=2*math.pi*i/10; rr=3.5
        B.cyl((rr*math.cos(a),rr*math.sin(a),30.0+i*0.8),0.5,0.0,2.0,GL,seg=4,rot=(0.2*math.cos(a),0.2*math.sin(a),a))
    # ring wall + battlements
    B.lathe((0,0,0.8),[(13.4,0),(15.2,0),(15.2,7.2),(14.6,7.2),(14.6,7.6),(13.4,7.6),(13.4,0)],S,seg=40,cap=False)
    B.crenels((0,0,0.8),14.9,40,(1.2,0.8,1.0),S,z0=7.2)
    for i in range(24):
        a=2*math.pi*i/24+0.1
        if abs(math.sin(a+math.pi/2)) < 0.12 and math.cos(a)<0.2 and math.sin(a)<0: continue
        B.window((15.25*math.cos(a),15.25*math.sin(a),4.2),0.9,2.2,a-math.pi/2,WN,S) if i%2==0 else None
    # towers
    angs=[28,72,110,150,-152,-28]; hs=[26,31,29,24,27,22]; rs=[3.6,4.0,3.7,3.4,3.8,3.2]
    for a_d,h,r in zip(angs,hs,rs):
        a=math.radians(a_d); cx,cy=15.0*math.cos(a),15.0*math.sin(a)
        prof=[(r*1.35,-4),(r*1.25,0.8),(r,3),(r*0.95,h*0.45),(r*1.08,h*0.72),(r*0.92,h*0.78),(r*0.86,h)]
        B.lathe((cx,cy,0),prof,S,seg=18)
        B.lathe((cx,cy,h*0.78),[(r*1.5,0),(r*1.55,0.3),(r*1.4,0.7),(r*0.9,0.7)],S,seg=18)
        B.rail_ring((cx,cy,h*0.78+0.7),r*1.45,1.0,S,posts=14)
        B.lathe((cx,cy,h),leaf_profile(r*1.22,r*4.2,belly=0.4),RF,seg=18)
        B.cyl((cx,cy,h+r*4.2),0.0,0.35,0.001,GL,seg=4)
        B.cyl((cx,cy,h+r*4.1),0.45,0.0,2.4,GL,seg=4)
        for zf,cn in ((h*0.28,4),(h*0.55,4),(h*0.88,3)):
            rr=r*(0.95 if zf>h*0.4 else 1.1)
            for i in range(cn):
                aa=2*math.pi*i/cn+a
                B.window((cx+rr*math.cos(aa),cy+rr*math.sin(aa),zf),0.9,2.6,aa-math.pi/2,WN,S)
        for k in range(5):  # hanging vines
            aa=rng.uniform(0,6.28); rr=r*0.9
            top=h*0.74; ln=rng.uniform(5,12)
            pts=[(cx+rr*math.cos(aa)*(1+0.02*j),cy+rr*math.sin(aa)*(1+0.02*j),top-j*ln/6.0) for j in range(7)]
            B.tube(pts,[0.14]*7,IV,seg=5,color=(0.16,0.55,0.12))
            for j in range(1,7):
                p=pts[j]; B.ico((p[0],p[1],p[2]),0.45,IV,sub=1,s=(1,0.4,1),color=(0.12+rng.random()*0.2,0.5+rng.random()*0.35,0.1),rng=rng,jitter=0.2)
    # halls between keep and wall (gabled, green roofs)
    for a_d,w,dp,hh in ((90,12,6.5,9),(0,11,6.5,8),(180,11,6.5,8),(45,9,5.5,7.5),(135,9,5.5,7.5),(-45,9,5.5,7.5),(-135,9,5.5,7.5)):
        a=math.radians(a_d); rr=10.6
        c=(rr*math.cos(a),rr*math.sin(a),1.2)
        rz=a+math.pi/2
        B.box((c[0],c[1],c[2]+hh/2),(w,dp,hh),S,rot=(0,0,rz))
        B.prism((c[0],c[1],c[2]+hh),w+1.6,dp+1.4,5.0,RF,rot=(0,0,rz))
        for sgn in (-1,1):
            ofs=Vector((math.cos(a),math.sin(a),0))*(dp/2+0.05)
            tang=Vector((-math.sin(a),math.cos(a),0))
            for k in (-1,0,1):
                p=Vector(c)+ofs+tang*(k*w*0.28)+Vector((0,0,hh*0.5))
                B.window(p,1.3,3.0,a-math.pi/2,WN,S)
            break
    # front: grand gatehouse (local -Y)
    gy=-17.8
    B.box((0,gy,6.0),(9.2,5.2,12.0),S)
    for sx in (-1,1):
        cx=sx*6.2
        B.lathe((cx,gy,0),[(3.0,-4),(2.8,0),(2.4,14),(2.7,14.2)],S,seg=14)
        B.lathe((cx,gy,14.2),leaf_profile(3.1,9.5,belly=0.4),RF,seg=14)
        B.cyl((cx,gy,23.6),0.5,0.0,2.4,GL,seg=4)
        for zz in (5,10):
            B.window((cx+0.0,gy-2.45,zz),0.9,2.4,math.pi,WN,S)
    B.prism((0,gy,12.0),9.2+1.4,5.2+1.4,4.5,RF,rot=(0,0,math.pi/2))
    # arched entrance
    B.box((0,gy-2.62,3.4),(4.6,0.5,6.8),DK)
    B.cyl((0,gy-2.62,6.8),2.3,2.3,0.5,DK,seg=18,rot=(math.pi/2,0,0),base=False)
    B.box((-1.15,gy-2.45,3.0),(2.1,0.3,6.0),WD); B.box((1.15,gy-2.45,3.0),(2.1,0.3,6.0),WD)
    B.cyl((0,gy-2.45,6.0),2.2,2.2,0.3,WD,seg=18,rot=(math.pi/2,0,0),base=False)
    for k in range(18):
        a=math.pi*k/17
        B.box((2.75*math.cos(a),gy-2.7,6.8+2.75*math.sin(a)),(0.7,0.7,0.7),S,rot=(0,a,0)) if False else None
    B.box((-2.7,gy-2.7,3.5),(0.7,0.7,7.2),S); B.box((2.7,gy-2.7,3.5),(0.7,0.7,7.2),S)
    for k in range(13):
        a=math.pi*k/12
        B.box((2.7*math.cos(a),gy-2.72,6.9+2.7*math.sin(a)),(0.75,0.8,0.75),S,rot=(0,-a+math.pi/2,0)) 
    B.sphere((0,gy-2.9,9.9),0.55,GL,seg=10)
    # banners & lanterns at gate
    for sx in (-1,1):
        B.box((sx*3.6,gy-2.75,8.6),(1.3,0.1,4.2),BN)
        B.cyl((sx*3.6,gy-2.8,10.9),0.07,0.07,1.4,BZ,seg=6,rot=(0,math.pi/2,0),base=False) if False else None
        B.cyl((sx*3.3,gy-3.4,0.8),0.1,0.1,2.6,BZ,seg=8); B.sphere((sx*3.3,gy-3.4,3.7),0.4,LN,seg=10)
    # stairs from gate down to path
    for i in range(7):
        B.box((0,gy-3.6-i*0.9,1.2-i*0.17),(7.0+i*0.5,1.0,0.3+0.17*0),S) if False else B.box((0,gy-3.6-i*0.9,0.95-i*0.16),(7.0+i*0.5,0.95,0.5),S)
    # buttress roots and moss mounds on the terrace flank
    for i in range(14):
        a=2*math.pi*i/14+0.2; r0=16.8
        pts=[((r0-1.2+0.5*j)*math.cos(a+0.05*j),(r0-1.2+0.5*j)*math.sin(a+0.05*j),6.5-j*2.2) for j in range(5)]
        B.tube(pts,[0.35,0.5,0.7,0.9,1.1],BK,seg=7,cap=False)
    for i in range(36):
        a=rng.uniform(0,6.28); rr=rng.uniform(15.5,20.3)
        B.ico((rr*math.cos(a),rr*math.sin(a),1.2),rng.uniform(0.7,1.5),MO,sub=1,s=(1,1,0.45),jitter=0.2,rng=rng)
    for i in range(18):
        a=2*math.pi*i/18+0.08; r=15.4
        B.cyl((r*math.cos(a),r*math.sin(a),8.0),0.12,0.12,0.5,BZ,seg=6); B.sphere((r*math.cos(a),r*math.sin(a),8.7),0.28,LN,seg=8)
    dx,dy=face_to[0]-pos[0],face_to[1]-pos[1]
    rz=math.atan2(dx,-dy)
    col=L.get_collection('CASTLE_FOREST')
    return B.build(col,loc=(pos[0],pos[1],ground_z),rot_z=rz)
