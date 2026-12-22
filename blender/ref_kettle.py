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

def tube(pts,r,m):
    cu=bpy.data.curves.new('t','CURVE'); cu.dimensions='3D'; cu.bevel_depth=1; cu.bevel_resolution=8; cu.resolution_u=20; cu.use_fill_caps=True
    sp=cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts)-1)
    for q,p in zip(sp.bezier_points,pts): q.co=p[:3]; q.radius=p[3] if len(p)>3 else r; q.handle_left_type=q.handle_right_type='AUTO'
    o=bpy.data.objects.new('t',cu); S.collection.objects.link(o); cu.materials.append(m); return o
# enamel kettle: round belly, painted band, brass knob, wooden grip
lathe([(0,0),(.058,0),(.070,.006),(.086,.030),(.092,.058),(.086,.090),(.066,.116),(.050,.124),(0,.124)],0,CREAM,96); lathe([(.0585,-.001),(.0705,.004),(.077,.014),(.0745,.015)],0,BLUE,96)
lathe([(.0905,.044),(.0935,.047),(.0938,.068),(.0908,.072)],0,BLUE,96); lathe([(.053,.120),(.054,.126),(.046,.134),(.020,.143),(0,.144)],0,CREAM,96); lathe([(.052,.1195),(.0555,.122),(.0545,.1275),(.051,.127)],0,BLUE,96)
bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=24,radius=.0115,location=(0,0,.155)); o=bpy.context.object;o.data.materials.append(BRASS); [setattr(p,'use_smooth',True) for p in o.data.polygons]; cyl(.006,.012,(0,0,.145),BRASS)
tube([(.070,0,.048,.021),(.112,0,.066,.017),(.136,0,.102,.0125),(.156,0,.122,.0105)],1,CREAM); tube([(.150,0,.1165,.0125),(.158,0,.1245,.0125)],1,BLUE)
tube([(-.064,0,.112,.0048),(-.074,0,.160,.0048),(-.048,0,.205,.0048)],1,BRASS); tube([(.064,0,.112,.0048),(.074,0,.160,.0048),(.048,0,.205,.0048)],1,BRASS); tube([(-.050,0,.204,.0105),(0,0,.217,.0125),(.050,0,.204,.0105)],1,WOOD)
for s_ in(-1,1): bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,radius=.009,location=(s_*.066,0,.110)); bpy.context.object.data.materials.append(BRASS)
beads(.073,.0905,1,.0046)
# light, camera, plain backdrop
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.93,.93,.93,1); w.node_tree.nodes['Background'].inputs[1].default_value=.75
def area(loc,e,s):
    l=bpy.data.lights.new('a','AREA'); l.energy=e;l.size=s;o=bpy.data.objects.new('a',l);o.location=loc;S.collection.objects.link(o);o.rotation_euler=(Vector((0,0,.12))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((.7,-.8,.9),7,.5); area((-.8,-.6,.4),3,.7)
c=bpy.data.cameras.new('c'); c.lens=70; co=bpy.data.objects.new('c',c); S.collection.objects.link(co); S.camera=co; loc=Vector((.35,-1.05,.42)); co.location=loc; co.rotation_euler=(Vector((0.005,0,.118))-loc).to_track_quat('-Z','Y').to_euler()
S.render.engine='CYCLES'; S.cycles.samples=20; S.cycles.use_denoising=True; S.view_settings.view_transform='Standard'; S.render.resolution_x=900;S.render.resolution_y=900;S.render.film_transparent=False
S.render.filepath=sys.argv[-1]; bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1].replace('.png','.blend'))
