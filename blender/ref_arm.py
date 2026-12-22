import bpy, math, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
def mat(n,c,r=.4,m=0,coat=0):
    x=bpy.data.materials.new(n); x.use_nodes=True; b=x.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=r; b.inputs['Metallic'].default_value=m; b.inputs['Coat Weight'].default_value=coat; return x
CREAM=mat('cream',(.86,.78,.60),.22,0,.6); BLUE=mat('blue',(.02,.09,.36),.22,0,.6); BRASS=mat('brass',(.72,.46,.14),.3,1); WOOD=mat('wood',(.30,.12,.045),.45); DARK=mat('dark',(.05,.05,.055),.5,.7); RUB=mat('rub',(.03,.03,.03),.8)
BEAD=[mat('b%d'%i,c,.25,0,.4) for i,c in enumerate([(.75,.03,.03),(.92,.9,.85),(.02,.12,.5),(.95,.55,.02),(.03,.35,.12)])]
def lathe(prof,z0,m,seg=64,name='l',axis='Z',loc=(0,0,0)):
    vs=[];fs=[];n=len(prof)
    for i in range(seg):
        a=2*math.pi*i/seg
        for r,z in prof: vs.append((r*math.cos(a),r*math.sin(a),z+z0))
    for i in range(seg):
        for j in range(n-1): fs.append((i*n+j,((i+1)%seg)*n+j,((i+1)%seg)*n+j+1,i*n+j+1))
    me=bpy.data.meshes.new(name); me.from_pydata(vs,[],fs); o=bpy.data.objects.new(name,me); S.collection.objects.link(o)
    for p in me.polygons:p.use_smooth=True
    me.materials.append(m); o.location=loc
    if axis=='Y': o.rotation_euler=(math.pi/2,0,0)
    s=o.modifiers.new('s','SUBSURF'); s.levels=s.render_levels=1; return o
def cyl(r,h,loc,m,axis='Z',bev=.003):
    bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=h,vertices=48,location=loc,rotation=(math.pi/2,0,0) if axis=='Y' else (0,math.pi/2,0) if axis=='X' else (0,0,0)); o=bpy.context.object; o.data.materials.append(m)
    b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=3; 
    for p in o.data.polygons:p.use_smooth=True
    o.data.polygons; return o
def beads(z,r,rows=4,br=.0048):
    n=int(2*math.pi*r/(br*2.02))
    for k in range(rows):
        for i in range(n):
            a=2*math.pi*i/n; c=BEAD[(0 if k in(0,rows-1) else (1+((i//3+k)%4)))]
            o=PROTO[c.name].copy(); o.location=(r*math.cos(a),r*math.sin(a),z+k*br*1.95); o.scale=[br]*3; S.collection.objects.link(o)
PROTO={}
for b in BEAD:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14,ring_count=8,radius=1,location=(0,0,-50)); o=bpy.context.object; o.data.materials.append(b); PROTO[b.name]=o
    for p in o.data.polygons:p.use_smooth=True
# base: clamp + turntable
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-.03)); o=bpy.context.object; o.scale=(.12,.10,.03); o.data.materials.append(WOOD); b=o.modifiers.new('b','BEVEL'); b.width=.012;b.segments=4
lathe([(0,0),(.056,0),(.060,.006),(.060,.022),(.052,.032),(.045,.034),(0,.034)],-.012,CREAM); lathe([(.0595,0),(.063,.002),(.063,.008),(.0595,.010)],-.012,BLUE)
def joint(z,r,w):
    cyl(r,w,(0,0,z),BRASS,'Y',.004); cyl(r*.72,w+.010,(0,0,z),CREAM,'Y',.004); cyl(r*.42,w+.018,(0,0,z),BLUE,'Y',.003); cyl(r*.16,w+.024,(0,0,z),BRASS,'Y',.002)
joint(.05,.040,.070)
def limb(z0,L,r):
    prof=[(r*.62,.0),(r*.86,.012),(r*1.0,.04),(r*1.04,L*.35),(r*.92,L*.65),(r*.74,L-.02),(r*.60,L)]
    lathe(prof,z0,CREAM); lathe([(r*.63,-.004),(r*.72,-.002),(r*.72,.006),(r*.63,.008)],z0,BLUE); lathe([(r*.60,-.006),(r*.70,-.004),(r*.70,.005),(r*.60,.007)],z0+L,BLUE)
    for s in(-1,1): # wood inlay
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1,location=(0,s*r*.80,z0+L*.42)); o=bpy.context.object;o.scale=(r*.46,r*.30,L*.24);o.data.materials.append(WOOD)
        for p in o.data.polygons:p.use_smooth=True
limb(.088,.226,.040); beads(.292,.0325,4); joint(.35,.034,.060); limb(.384,.212,.033); beads(.572,.0275,4); joint(.63,.027,.050)
# wrist + cup cradle ring, gripping pads
cyl(.013,.045,(.030,0,.63),BRASS,'X'); cyl(.020,.020,(.046,0,.63),WOOD,'X')
bpy.ops.mesh.primitive_torus_add(major_radius=.043,minor_radius=.0065,major_segments=64,minor_segments=16,location=(.098,0,.63)); o=bpy.context.object;o.data.materials.append(BLUE)
for p in o.data.polygons:p.use_smooth=True
bpy.ops.mesh.primitive_torus_add(major_radius=.040,minor_radius=.005,major_segments=64,minor_segments=16,location=(.098,0,.585)); o=bpy.context.object;o.data.materials.append(BRASS)
for a in range(4):
    t=math.pi/4+a*math.pi/2; cyl(.004,.046,(.098+.0425*math.cos(t),.0425*math.sin(t),.607),BRASS)
# light, camera, plain backdrop
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.93,.93,.93,1); w.node_tree.nodes['Background'].inputs[1].default_value=.75
def area(loc,e,s):
    l=bpy.data.lights.new('a','AREA'); l.energy=e;l.size=s;o=bpy.data.objects.new('a',l);o.location=loc;S.collection.objects.link(o);o.rotation_euler=(Vector((0,0,.3))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((.9,-1.1,1.1),14,.7); area((-1.0,-.8,.5),6,.9)
c=bpy.data.cameras.new('c'); c.lens=70; co=bpy.data.objects.new('c',c); S.collection.objects.link(co); S.camera=co; loc=Vector((.80,-1.75,.52)); co.location=loc; co.rotation_euler=(Vector((.02,0,.302))-loc).to_track_quat('-Z','Y').to_euler()
S.render.engine='CYCLES'; S.cycles.samples=48; S.cycles.use_denoising=True; S.view_settings.view_transform='Standard'; S.render.resolution_x=1024;S.render.resolution_y=1024;S.render.film_transparent=False
S.render.filepath=sys.argv[-1]; bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1].replace('.png','.blend'))
