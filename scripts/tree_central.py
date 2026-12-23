"""Central magical tree - Aether Tree."""
import bpy, math, random
from mathutils import Vector
import aetheria_lib as L

def trunk_r(z): return 2.7+4.3*math.exp(-z/6.5)
def trunk_c(z): return (1.3*math.sin(z*0.11), 1.0*math.cos(z*0.09+0.5))

def branch_path(a,z0,Lr,Lz,r0,wig,rng,n=9,start=None):
    cx,cy=(trunk_c(z0) if start is None else (start[0],start[1]))
    pts=[];rad=[]
    for i in range(n):
        t=i/(n-1)
        rr=2.0+Lr*t
        w=wig*math.sin(t*5+a*3)
        ang=a+0.18*math.sin(t*4+a)
        pts.append((cx+rr*math.cos(ang),cy+rr*math.sin(ang),z0+Lz*(1-(1-t)**2.2)+w))
        rad.append(max(0.3,r0*(1-t)**0.8+0.28))
    return pts,rad

def leaf_color(rng):
    k=rng.random()
    if k<0.55: return (0.03+rng.random()*0.04,0.30+rng.random()*0.22,0.07+rng.random()*0.05)
    if k<0.85: return (0.02,0.38+rng.random()*0.2,0.18+rng.random()*0.15)
    return (0.16+rng.random()*0.1,0.45+rng.random()*0.2,0.06)

def build(pos, ground_z):
    rng=random.Random(21)
    B=L.Builder('TREE_Central_AetherTree',['M_TreeBark','M_TreeLeaves','M_TreeGlow','M_Crystal','M_CrystalBlue','M_Moss','M_Ivy'])
    BK,LF,GL,CR,CB,MO,IV='M_TreeBark','M_TreeLeaves','M_TreeGlow','M_Crystal','M_CrystalBlue','M_Moss','M_Ivy'
    # trunk
    zs=[-4+i*3.2 for i in range(14)]
    pts=[(trunk_c(z)[0],trunk_c(z)[1],z) for z in zs]
    B.tube(pts,[trunk_r(max(z,0))*(1+0.05*math.sin(z*1.3)) for z in zs],BK,seg=18)
    # rope-like ridges and glowing veins spiralling up the trunk
    for k in range(6):
        ph=2*math.pi*k/6; P=[];R=[]
        for i in range(26):
            z=i*1.35; c=trunk_c(z); a=ph+z*0.19; r=trunk_r(z)*0.97
            P.append((c[0]+r*math.cos(a),c[1]+r*math.sin(a),z)); R.append(0.5*(1-i/32)+0.12)
        B.tube(P,R,BK,seg=6)
    for k in range(4):
        ph=2*math.pi*k/4+0.4; P=[];R=[]
        for i in range(30):
            z=2+i*1.15; c=trunk_c(z); a=ph-z*0.21; r=trunk_r(z)+0.08
            P.append((c[0]+r*math.cos(a),c[1]+r*math.sin(a),z)); R.append(0.17)
        B.tube(P,R,GL,seg=5)
    # roots
    big=[]
    for i in range(10):
        a=2*math.pi*i/10+rng.uniform(-0.12,0.12); Lr=rng.uniform(13,17)
        P=[];R=[]
        for j in range(9):
            t=j/8; rr=3.2+Lr*t; zz=8.0*(1-t)**2.4-1.4*t+0.25*math.sin(t*9+i)
            ang=a+0.22*math.sin(t*5+i)
            c=trunk_c(max(zz,0)*0.2)
            P.append((c[0]+rr*math.cos(ang),c[1]+rr*math.sin(ang),zz)); R.append(2.1*(1-0.88*t)+0.18)
        B.tube(P,R,BK,seg=9); big.append((a,P))
        for sgn in (-1,1):
            s0=P[4]; aa=a+sgn*0.5; P2=[];R2=[]
            for j in range(6):
                t=j/5; P2.append((s0[0]+9*t*math.cos(aa),s0[1]+9*t*math.sin(aa),max(s0[2]*(1-t)-0.9*t,-1.6))); R2.append(0.85*(1-0.85*t)+0.12)
            B.tube(P2,R2,BK,seg=7)
    # crystals among the roots
    for a,P in big[::1]:
        px,py,pz=P[5]
        for k in range(rng.randint(2,4)):
            s=rng.uniform(2.0,5.5); ox,oy=rng.uniform(-1.6,1.6),rng.uniform(-1.6,1.6)
            m=CR if rng.random()<0.65 else CB
            B.cyl((px+ox,py+oy,pz-0.4),s*0.16,0.0,s,m,seg=6,rot=(rng.uniform(-.35,.35),rng.uniform(-.35,.35),rng.uniform(0,6)))
    for i in range(22):
        a=rng.uniform(0,6.28); rr=rng.uniform(4.5,13)
        B.ico((rr*math.cos(a),rr*math.sin(a),0.1),rng.uniform(0.8,1.9),MO,sub=1,s=(1,1,0.4),jitter=0.2,rng=rng)
    # branches
    tips=[]; nb=9
    for i in range(nb):
        a=2*math.pi*i/nb+rng.uniform(-0.2,0.2); z0=22+rng.uniform(0,11)
        Lr=rng.uniform(15,19); Lz=rng.uniform(10,17); r0=rng.uniform(1.5,2.1)
        P,R=branch_path(a,z0,Lr,Lz,r0,1.0,rng)
        B.tube(P,R,BK,seg=10); tips.append((P[-1],1.0)); 
        for j in (3,5,6):
            sa=a+rng.choice((-1,1))*rng.uniform(0.5,0.95); base=P[j]
            Lr2=Lr*rng.uniform(0.35,0.55); Lz2=Lz*rng.uniform(0.35,0.6)
            P2,R2=branch_path(sa,base[2],Lr2,Lz2,R[j]*0.85,0.6,rng,n=7,start=(base[0]-2.0*math.cos(sa),base[1]-2.0*math.sin(sa)))
            # shift sub-branch to start exactly at the parent point
            dx=base[0]-P2[0][0]; dy=base[1]-P2[0][1]
            P2=[(p[0]+dx,p[1]+dy,p[2]) for p in P2]
            B.tube(P2,R2,BK,seg=8); tips.append((P2[-1],0.8))
            tips.append((P2[len(P2)//2],0.55))
        tips.append((P[len(P)//2+1],0.6))
    # crown foliage
    for (p,sc) in tips:
        nclump=3 if sc>0.7 else 2
        for k in range(nclump):
            r=rng.uniform(3.8,6.2)*sc
            ox,oy,oz=rng.uniform(-3,3)*sc,rng.uniform(-3,3)*sc,rng.uniform(-1.2,2.6)*sc
            col=leaf_color(rng); glow=rng.choice((0.0,0.0,0.0,0.0,0.0,0.25,0.5))
            B.ico((p[0]+ox,p[1]+oy,p[2]+oz),r,LF,sub=2,s=(1,1,0.72),jitter=0.16,rng=rng,color=(col[0],col[1],col[2],glow))
            for q in range(3):
                B.ico((p[0]+ox+rng.uniform(-r,r)*0.9,p[1]+oy+rng.uniform(-r,r)*0.9,p[2]+oz+rng.uniform(-0.4,r*0.6)),r*rng.uniform(0.35,0.55),LF,sub=1,jitter=0.2,rng=rng,color=(col[0]*1.2,min(col[1]*1.25,0.9),col[2],glow*0.5))
    for i in range(30):   # canopy top filler
        a=rng.uniform(0,6.28); rr=rng.uniform(0,13); zz=rng.uniform(40,54)
        col=leaf_color(rng)
        B.ico((rr*math.cos(a),rr*math.sin(a),zz),rng.uniform(3.0,5.0),LF,sub=2,s=(1,1,0.7),jitter=0.18,rng=rng,color=(col[0],col[1],col[2],rng.choice((0,0,0,0.3))))
    # hanging crystals + ivy
    for i in range(14):
        a=rng.uniform(0,6.28); rr=rng.uniform(5,16); zz=rng.uniform(34,46); s=rng.uniform(1.6,3.8)
        m=CB if i%2 else CR
        B.cyl((rr*math.cos(a),rr*math.sin(a),zz),s*0.2,0.0,s*1.4,m,seg=6,rot=(0.15,0.1,a)); B.cyl((rr*math.cos(a),rr*math.sin(a),zz),s*0.2,0.0,-s*1.1,m,seg=6,rot=(0.15,0.1,a))
    for i in range(26):
        a=rng.uniform(0,6.28); rr=rng.uniform(6,18); top=rng.uniform(32,45); ln=rng.uniform(5,11)
        P=[(rr*math.cos(a)+0.3*math.sin(j),rr*math.sin(a),top-j*ln/6) for j in range(7)]
        B.tube(P,[0.1]*7,IV,seg=5,color=(0.1,0.45,0.12))
        for j in range(1,7):
            q=P[j]; B.ico(q,0.4,IV,sub=1,s=(1,0.4,1),color=(0.1+rng.random()*0.2,0.45+rng.random()*0.3,0.12),jitter=0.2,rng=rng)
    col=L.get_collection('CENTRAL_TREE')
    return B.build(col,loc=(pos[0],pos[1],ground_z),rot_z=0.0,smooth=True)
