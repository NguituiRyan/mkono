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

CANVAS=mat('canvas',(.10,.22,.17),.8); STEEL=mat('steel',(.55,.57,.6),.28,1); LEATH=mat('leath',(.22,.09,.035),.6)
def tube(pts,r,m,closed=False):
    cu=bpy.data.curves.new('t','CURVE'); cu.dimensions='3D'; cu.bevel_depth=r; cu.bevel_resolution=5; cu.resolution_u=12
    sp=cu.splines.new('NURBS'); sp.points.add(len(pts)-1)
    for p,q in zip(sp.points,pts): p.co=(*q,1)
    sp.use_endpoint_u=True; sp.order_u=3; sp.use_cyclic_u=closed; o=bpy.data.objects.new('t',cu); S.collection.objects.link(o); cu.materials.append(m); return o
def torus(R,r,loc,m,tilt=0):
    bpy.ops.mesh.primitive_torus_add(major_radius=R,minor_radius=r,major_segments=72,minor_segments=14,location=loc,rotation=(math.pi/2+tilt,0,0)); o=bpy.context.object;o.data.materials.append(m)
    for p in o.data.polygons:p.use_smooth=True
def box(loc,sc,m,rot=(0,0,0),bw=.015):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc,rotation=rot); o=bpy.context.object;o.scale=sc;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m);b=o.modifiers.new('b','BEVEL');b.width=bw;b.segments=4
    for p in o.data.polygons:p.use_smooth=True
for s in(-1,1):
    y=s*.29
    torus(.29,.019,(-.10,y,.31),RUB); torus(.268,.008,(-.10,y,.31),STEEL); torus(.255,.007,(-.10,y+s*.030,.31),BLUE)
    cyl(.032,.06,(-.10,y,.31),BRASS,'Y')
    for i in range(12):
        a=2*math.pi*i/12; tube([(-.10,y,.31),(-.10+.134*math.cos(a),y,.31+.134*math.sin(a)),(-.10+.268*math.cos(a),y,.31+.268*math.sin(a))],.0028,STEEL)
    yy=s*.225
    tube([(-.21,yy,.97),(-.21,yy,.96),(-.20,yy,.70),(-.19,yy,.46),(-.17,yy,.28),(-.16,yy,.27)],.0125,BLUE)
    tube([(-.21,yy,.96),(-.24,yy,.975),(-.31,yy,.975)],.0125,BLUE); tube([(-.27,yy,.975),(-.34,yy,.975)],.018,RUB)
    tube([(-.20,yy,.50),(.10,yy,.50),(.24,yy,.50),(.28,yy,.47),(.31,yy,.30),(.36,yy,.14),(.38,yy,.12)],.0125,BLUE)
    tube([(-.19,yy,.70),(.10,yy,.70),(.16,yy,.69),(.17,yy,.60),(.17,yy,.50)],.0125,BLUE)
    tube([(-.17,yy,.30),(.10,yy,.28),(.20,yy,.26)],.011,BLUE); tube([(.20,yy,.50),(.20,yy,.28),(.20,yy,.17)],.011,BLUE)
    torus(.07,.018,(.21,yy,.09),RUB); cyl(.05,.022,(.21,yy,.09),CREAM,'Y')
    box((-.03,yy,.722),(.27,.055,.03),WOOD,(0,0,0),.012)
    box((.42,s*.115,.10),(.17,.15,.014),WOOD,(0,-.12,0),.006)
box((.02,0,.515),(.42,.41,.055),CANVAS,(0,-.03,0),.024)
box((-.205,0,.74),(.035,.41,.40),CANVAS,(0,-.04,0),.014)
for i,zz in enumerate((.60,.74,.88)): box((-.183,0,zz),(.012,.40,.026),LEATH,(0,-.04,0),.005)
# light, camera, plain backdrop
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.93,.93,.93,1); w.node_tree.nodes['Background'].inputs[1].default_value=.75
def area(loc,e,s):
    l=bpy.data.lights.new('a','AREA'); l.energy=e;l.size=s;o=bpy.data.objects.new('a',l);o.location=loc;S.collection.objects.link(o);o.rotation_euler=(Vector((0,0,.5))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((1.6,-1.6,2.0),60,1.0); area((-1.6,-1.2,1.2),25,1.2)
c=bpy.data.cameras.new('c'); c.lens=62; co=bpy.data.objects.new('c',c); S.collection.objects.link(co); S.camera=co; loc=Vector((2.0,-2.3,1.25)); co.location=loc; co.rotation_euler=(Vector((0,0,.47))-loc).to_track_quat('-Z','Y').to_euler()
S.render.engine='CYCLES'; S.cycles.samples=24; S.cycles.use_denoising=True; S.view_settings.view_transform='Standard'; S.render.resolution_x=900;S.render.resolution_y=900;S.render.film_transparent=False
S.render.filepath=sys.argv[-1]; bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1].replace('.png','.blend'))
