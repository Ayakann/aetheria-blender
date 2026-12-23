"""AETHERIA - extra materials (reuses the existing M_* library, adds emissive accents)."""
import bpy
def emissive(name,color,strength,base=(0.02,0.03,0.02),rough=0.35,alpha=1.0):
    m=bpy.data.materials.get(name)
    if m: return m
    m=bpy.data.materials.new(name); m.use_nodes=True
    nt=m.node_tree; p=[n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'][0]
    p.inputs['Base Color'].default_value=(*base,1); p.inputs['Roughness'].default_value=rough
    p.inputs['Emission Color'].default_value=(*color,1); p.inputs['Emission Strength'].default_value=strength
    m['aeth_glow']=strength
    return m
def ensure_all():
    emissive('M_ForestGlow',(0.15,1.0,0.4),6.0)
    emissive('M_WindowForest',(0.75,1.0,0.45),4.0,base=(0.03,0.05,0.02))
    emissive('M_MoonGlow',(0.65,0.82,1.0),7.0,base=(0.6,0.7,0.9))
    emissive('M_Orb',(0.8,0.9,1.0),12.0,base=(1,1,1))
    emissive('M_TreeGlow',(0.3,1.0,0.75),8.0)
    emissive('M_Firefly',(1.0,0.95,0.55),25.0,base=(1,1,0.6))
ensure_all()
