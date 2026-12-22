# Seated figures for Mkono. usage: blender -b -P ref_person.py -- shosho|baraka <res> <samples> out.png   (x forward, y left, z up, metres)
import bpy, math, sys
from mathutils import Vector
who,res,smp,out=sys.argv[-4],int(sys.argv[-3]),int(sys.argv[-2]),sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene
def mat(n,c,r=.5,m=0,coat=0):
    x=bpy.data.materials.new(n); x.use_nodes=True; b=x.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=r; b.inputs['Metallic'].default_value=m; b.inputs['Coat Weight'].default_value=coat; return x
def kitenge(n,stops,scale=9,rings=26):      # printed cloth: concentric rings round scattered dots
    x=mat(n,stops[0],.75); t=x.node_tree; N=t.nodes; L=t.links
    tc=N.new('ShaderNodeTexCoord'); v=N.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value=scale; v.inputs['Randomness'].default_value=.35
    m=N.new('ShaderNodeMath'); m.operation='MULTIPLY'; m.inputs[1].default_value=rings; s=N.new('ShaderNodeMath'); s.operation='PINGPONG'; s.inputs[1].default_value=1
    r=N.new('ShaderNodeValToRGB'); r.color_ramp.interpolation='CONSTANT'; e=r.color_ramp.elements
    e[0].color=(*stops[0],1); e[1].position=.42; e[1].color=(*stops[1],1); q=e.new(.72); q.color=(*stops[2],1)
    L.new(tc.outputs['Object'],v.inputs['Vector']); L.new(v.outputs['Distance'],m.inputs[0]); L.new(m.outputs[0],s.inputs[0]); L.new(s.outputs[0],r.inputs[0]); L.new(r.outputs[0],N['Principled BSDF'].inputs['Base Color']); return x
def smooth(o):
    for p in o.data.polygons:p.use_smooth=True
def ell(loc,sc,m,rot=(0,0,0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=28,radius=1,location=loc,rotation=rot); o=bpy.context.object; o.scale=sc; o.data.materials.append(m); smooth(o); return o
def blob(chains,m,vox=.007,it=10):          # spheres strung along chains, welded and smoothed into one soft body
    obs=[]
    for ch in chains:
        for (a,ra),(b,rb) in zip(ch,ch[1:]):
            a,b=Vector(a),Vector(b); n=max(2,int((b-a).length/(min(ra,rb)*.28)))
            for i in range(n+1):
                t=i/n; bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=ra+(rb-ra)*t,location=a.lerp(b,t)); obs.append(bpy.context.object)
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]; bpy.ops.object.join(); o=bpy.context.object; bpy.ops.object.transform_apply(location=True,rotation=True,scale=True); o.data.materials.clear(); o.data.materials.append(m)
    r=o.modifiers.new('r','REMESH'); r.mode='VOXEL'; r.voxel_size=vox; r.use_smooth_shade=True; s=o.modifiers.new('s','SMOOTH'); s.iterations=it; s.factor=.5; return o
def ring(loc,R,r,m,rot=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R,minor_radius=r,major_segments=56,minor_segments=12,location=loc,rotation=rot); o=bpy.context.object; o.data.materials.append(m); smooth(o); return o
EYEW=mat('eyew',(.88,.85,.78),.2,0,.5); IRIS=mat('iris',(.035,.014,.006),.12,0,1); LIP=mat('lip',(.27,.075,.055),.45); GOLD=mat('gold',(.75,.48,.12),.3,1)
def tube(pts,rs,m):                         # tapered soft line laid on the face
    cu=bpy.data.curves.new('t','CURVE'); cu.dimensions='3D'; cu.bevel_depth=1; cu.bevel_resolution=6; cu.resolution_u=16; cu.use_fill_caps=True
    sp=cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts)-1)
    for q,p,r in zip(sp.bezier_points,pts,rs): q.co=p; q.radius=r; q.handle_left_type=q.handle_right_type='AUTO'
    o=bpy.data.objects.new('t',cu); S.collection.objects.link(o); cu.materials.append(m); return o
def face(c,k,SK,BR,brow=.0042,jaw=.066,round_=1):
    P=lambda x,y,z:(c[0]+x*k,c[1]+y*k,c[2]+z*k)
    ch=[[(P(-.014,0,.030),.100*k),(P(.004,0,.022),.097*k)],[(P(.014,0,-.030),.082*k),(P(.022,0,-.062+(.066-jaw)*2.4),jaw*k)],[(P(-.03,0,-.02),.080*k),(P(0,0,-.05),.066*k)]]
    for q in(-1,1): ch+= [[(P(.050,q*.036,-.026),.0385*k*round_),(P(.044,q*.040,-.030),.0385*k*round_)],[(P(.030,q*.018,-.070),.045*k),(P(.034,0,-.074),.045*k)]]
    h=blob(ch,SK,.0042*k,14)
    bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); ev=h.evaluated_get(dg)
    def on(y,z,d=0):                        # point on the skin at (y,z), pushed out by d
        ok,q,n,_=ev.ray_cast(Vector(P(.5,y,z)),Vector((-1,0,0))); q=q+n*d*k; return q
    n0=on(0,.004)
    blob([[(tuple(on(0,.022,-.008)),.0085*k),(tuple(on(0,-.010,.000)),.0125*k),(tuple(on(0,-.017,.003)),.0135*k)],[(tuple(on(-.0125,-.0195,.000)),.0095*k),(tuple(on(.0125,-.0195,.000)),.0095*k)]],SK,.0022*k,6)
    for q in(-1,1):
        e=on(q*.036,.018,-.0085); ell(e,(.0150*k,.0205*k,.0172*k),EYEW,(0,0,q*.30)); i=on(q*.0345,.0175,.0030); ell(i,(.0060*k,.0118*k,.0128*k),IRIS,(0,0,q*.26)); ell(i+Vector((.0052*k,.0035*k,.0045*k)),(.0022*k,.0030*k,.0030*k),EYEW)
        tube([on(q*.0165,.0150,.0005),on(q*.027,.0325,.0045),on(q*.043,.0325,.0040),on(q*.0575,.0170,.0005)],[.0022*k,.0050*k,.0050*k,.0022*k],SK)
        tube([on(q*.0185,.0135,.0005),on(q*.036,.0010,.0010),on(q*.0555,.0150,.0005)],[.0016*k,.0030*k,.0016*k],SK)
        tube([on(q*.018,.0480,.001),on(q*.035,.0580,.001),on(q*.055,.0500,.001)],[brow*.8*k,brow*k,brow*.4*k],BR)
        ell(P(-.008,q*.098,.004),(.017*k,.0095*k,.027*k),SK,(0,0,q*.35))
    L=lambda y,z,d:on(y,z,d)
    tube([L(-.030,-.0440,.000),L(-.013,-.0485,.0025),L(0,-.0500,.0030),L(.013,-.0485,.0025),L(.030,-.0440,.000)],[.0020*k,.0048*k,.0044*k,.0048*k,.0020*k],LIP)
    tube([L(-.028,-.0455,.000),L(-.013,-.0560,.0020),L(0,-.0585,.0025),L(.013,-.0560,.0020),L(.028,-.0455,.000)],[.0016*k,.0052*k,.0060*k,.0052*k,.0016*k],LIP)
def hand(p,s,SK,k=1,yaw=0):                 # palm down on the lap, thumb inward
    x,y,z=p; ch=[[((x-.045*k,y,z+.004),.021*k),((x+.012*k,y,z),.025*k)]]
    for i in range(4):
        o=(i-1.5)*.0145*k; ch.append([((x+.018*k,y+o,z),.0105*k),((x+.058*k-abs(i-1.4)*.006*k,y+o*1.12,z-.006*k),.0092*k)])
    ch.append([((x-.012*k,y-s*.022*k,z),.011*k),((x+.026*k,y-s*.040*k,z-.004*k),.0095*k)]); blob(ch,SK,.0032*k,4)
if who=='shosho':
    SK=mat('skin',(.155,.060,.028),.42,0,.12); GREY=mat('grey',(.42,.40,.38),.8); DR=kitenge('dress',[(.012,.17,.17),(.93,.56,.06),(.85,.80,.66)],5.2,6.4); SH=kitenge('shawl',[(.52,.035,.025),(.90,.78,.55),(.52,.035,.025)],9,5); WR=kitenge('wrap',[(.80,.22,.02),(.93,.70,.12),(.35,.03,.05)],11,5); LE=mat('sandal',(.16,.06,.025),.6)
    H=(-.005,0,1.185); face(H,1.06,SK,GREY,.0042,.062)
    blob([[((-.055,0,1.00),.052),((-.025,0,1.09),.050)]],SK,.006,6)
    blob([[((-.075,0,.63),.150),((-.085,0,.80),.135),((-.075,0,.93),.120)],[((-.075,-.115,.945),.058),((-.075,.115,.945),.058)],[((-.05,-.055,.64),.120),((.27,-.095,.612),.088)],[((-.05,.055,.64),.120),((.27,.095,.612),.088)],[((.02,0,.62),.105),((.27,0,.600),.075)],
          [((.27,-.095,.612),.088),((.325,-.10,.30),.086)],[((.27,.095,.612),.088),((.325,.10,.30),.086)],[((.27,0,.600),.080),((.330,0,.30),.082)]],DR,.008,9)
    for s in(-1,1):
        blob([[((-.075,s*.150,.935),.062),((-.045,s*.215,.79),.056)]],DR,.007,6); ring((-.045,s*.216,.785),.0535,.0065,GOLD,(s*.35,.2,0))
        blob([[((-.045,s*.215,.79),.041),((-.025,s*.225,.735),.039),((.10,s*.135,.735),.030),((.150,s*.105,.728),.024)]],SK,.006,8); hand((.195,s*.090,.722),s,SK,1.02)
        blob([[((.335,s*.090,.26),.040),((.345,s*.090,.165),.034)]],SK,.006,5); blob([[((.340,s*.090,.150),.034),((.43,s*.095,.140),.033),((.465,s*.097,.137),.028)]],SK,.006,5); blob([[((.325,s*.090,.118),.030),((.47,s*.098,.116),.032)]],LE,.006,3)
        ring((-.004,s*.104,1.152),.013,.0032,GOLD,(math.pi/2,0,0))
    blob([[((-.085,-.165,.955),.050),((-.110,0,1.005),.050),((-.085,.165,.955),.050)],[((-.085,-.165,.955),.050),((.035,-.060,.865),.040),((.060,.012,.800),.034)],[((-.085,.165,.955),.050),((.035,.060,.865),.040),((.060,-.012,.800),.034)],[((.060,.0,.800),.036),((.078,.012,.735),.026)]],SH,.0065,7)
    # headwrap: band, crown and a knotted bow
    blob([[((-.040,0,1.262),.108),((-.062,0,1.305),.092)],[((.052,-.066,1.262),.030),((.082,0,1.275),.030),((.052,.066,1.262),.030)],[((-.05,-.088,1.235),.028),((.052,-.066,1.262),.030)],[((-.05,.088,1.235),.028),((.052,.066,1.262),.030)]],WR,.006,6)
    ell((.092,0,1.312),(.026,.026,.026),WR)
    for s in(-1,1): blob([[((.088,s*.012,1.315),.016),((.066,s*.062,1.362),.030),((.050,s*.088,1.372),.018)]],WR,.005,5)
    for i in range(15):
        a=-1.15+2.3*i/14; ell((-.030+.098*math.cos(a),.098*math.sin(a),1.048-.052*math.cos(a)),(.0095,)*3,[mat('n%d'%i,q,.25,0,.4) for q in[((.75,.03,.03),(.92,.9,.85),(.02,.12,.5),(.95,.55,.02))[i%4]]][0])
else:
    k=.80; SK=mat('skin',(.19,.078,.036),.42,0,.12); BL=mat('hair',(.012,.010,.010),.95); JU=mat('jumper',(.055,.012,.018),.9); JU.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.28,.018,.030,1); WH=mat('shirt',(.86,.85,.80),.7); SHO=mat('shorts',(.20,.21,.23),.8); SOCK=mat('sock',(.80,.79,.74),.85); SHOE=mat('shoe',(.015,.015,.017),.3,0,.6); ST=mat('stripe',(.92,.62,.08),.8)
    H=(.010,0,1.045); face(H,.98,SK,BL,.0040,.054,1.08)
    ell((H[0]-.026,0,H[2]+.046),(.1035,.1045,.098),BL); blob([[((-.035,0,.885),.040),((-.012,0,.955),.040)]],SK,.006,6)
    blob([[((-.060,0,.62),.108),((-.062,0,.74),.104),((-.055,0,.825),.092)],[((-.055,-.085,.835),.046),((-.055,.085,.835),.046)]],JU,.007,8)
    ring((-.060,0,.578),.098,.014,ST); 
    for s in(-1,1):
        blob([[((-.010,s*.015,.888),.018),((.030,s*.038,.868),.017),((.022,s*.052,.880),.012)]],WH,.004,3); blob([[((-.045,s*.030,.900),.020),((-.010,s*.015,.890),.018)]],WH,.004,3)
        blob([[((-.055,s*.105,.830),.048),((-.040,s*.165,.725),.040),((-.020,s*.172,.690),.038),((.095,s*.110,.680),.030)]],JU,.006,8); ring((.092,s*.112,.680),.0275,.0062,ST,(0,1.45,s*-.45)); hand((.145,s*.088,.664),s,SK,.86)
        blob([[((-.040,s*.055,.600),.082),((.170,s*.075,.592),.066)]],SHO,.006,7); blob([[((.150,s*.076,.592),.047),((.245,s*.080,.588),.044),((.262,s*.080,.545),.041),((.285,s*.080,.42),.034)]],SK,.006,7)
        blob([[((.280,s*.080,.44),.038),((.312,s*.080,.27),.031)]],SOCK,.006,5); ring((.280,s*.080,.445),.0365,.0055,ST,(0,-.18,0)); blob([[((.310,s*.080,.235),.036),((.385,s*.084,.222),.035),((.415,s*.086,.218),.031)]],SHOE,.005,5)
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(.93,.93,.93,1); bg.inputs[1].default_value=.8
T=Vector((.12,0,.74 if who=='shosho' else .66))
def area(loc,e,s):
    l=bpy.data.lights.new('a','AREA'); l.energy=e;l.size=s;o=bpy.data.objects.new('a',l);o.location=loc;S.collection.objects.link(o);o.rotation_euler=(T-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((2.0,-1.3,2.1),70,1.0); area((1.2,2.0,1.2),25,1.2)
c=bpy.data.cameras.new('c'); c.lens=62; co=bpy.data.objects.new('c',c); S.collection.objects.link(co); S.camera=co; loc=T+Vector((2.45,-1.45,.42))*(1 if who=='shosho' else .84); co.location=loc; co.rotation_euler=(T-loc).to_track_quat('-Z','Y').to_euler()
import os
if os.environ.get('HEAD'): t2=Vector((H[0]+.02,0,H[2]+.02)); co.location=t2+Vector((1.15,-.62,.10)); c.lens=100; co.rotation_euler=(t2-co.location).to_track_quat('-Z','Y').to_euler()
S.render.engine='CYCLES'; S.cycles.samples=smp; S.cycles.use_denoising=True; S.view_settings.view_transform='Standard'; S.render.resolution_x=res;S.render.resolution_y=int(res*1.25)
S.render.filepath=out; bpy.ops.render.render(write_still=True); os.environ.get('HEAD') or bpy.ops.wm.save_as_mainfile(filepath=out.replace('.png','.blend'))
