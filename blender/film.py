# The film's shots. On this machine: blender -b -P blender/film.py -- <shot> [first last step] ; RES=50 SAMPLES=32 for tests.
# On GitHub (film/*.blender.json) the scene is built here and film/tools/render_frames.py renders it, with Cycles.
# Everything that moves is the recorded physics in film/data. Same axes as the app: x forward, y the person's left, z up, metres.
import bpy, sys, os, math, json, time, numpy as np
from mathutils import Vector, Matrix, Quaternion, noise
from bpy_extras.object_utils import world_to_camera_view
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A=sys.argv[sys.argv.index('--')+1:]; PART=json.loads(os.environ['PART'])['s'] if 'PART' in os.environ else None; CY=bool(PART) and PART['engine']=='CYCLES'; SHOT=A[0]; FPS=30
D=lambda f:json.load(open(os.path.join(ROOT,'film','data',f),encoding='utf-8')); RUN=D('run.json'); TL=D('timeline.json'); SH={s['id']:s for s in TL['shots']}
COL=dict(cream='F3E4C4',cobalt='17409A',ink='14213D',tomato='D9381E',mustard='F2A81D',leaf='1F7A4D',chai='A8683A',brass='B8863B',wood='6B3A20',floor='8F3A2A',wall='EBD3A6',dado='1F6B66')
def lin(h,a=1): return tuple(((c/12.92) if c<=.04045 else ((c+.055)/1.055)**2.4) for c in (int(h[i:i+2],16)/255 for i in (0,2,4)))+(a,)
ease=lambda u:(lambda u:u*u*u*(10-15*u+6*u*u))(min(1,max(0,u))); out3=lambda u:1-(1-min(1,max(0,u)))**3; ramp=lambda t,a,b:min(1,max(0,(t-a)/(b-a))); mixv=lambda a,b,k:Vector(a).lerp(Vector(b),k)
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; C=S.collection
# ---------- render
S.render.engine='BLENDER_EEVEE'; S.render.resolution_x,S.render.resolution_y=1920,1080; S.render.resolution_percentage=int(os.environ.get('RES','100')); S.render.fps=FPS; E=S.eevee; E.taa_render_samples=int(os.environ.get('SAMPLES','14'))
E.use_raytracing=False; S.render.use_persistent_data=True; E.use_shadows=True; E.shadow_ray_count=1; E.shadow_step_count=4; E.volumetric_tile_size='8'; E.volumetric_samples=48; E.use_volumetric_shadows=True; E.volumetric_shadow_samples=8
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.view_settings.exposure=float(os.environ.get('EXP','.35')); S.render.image_settings.file_format='PNG'; S.render.image_settings.color_mode='RGB'; S.render.image_settings.compression=20
if CY:
    S.render.engine='CYCLES'; y=S.cycles; y.max_bounces=PART.get('bounces',7); y.diffuse_bounces=3; y.glossy_bounces=4; y.transmission_bounces=4; y.transparent_max_bounces=PART.get('transparent',48); y.volume_bounces=0; y.caustics_reflective=y.caustics_refractive=False; y.sample_clamp_indirect=4; y.sample_clamp_direct=0; y.use_light_tree=True; y.blur_glossy=.6
# ---------- small helpers
def mat(name,col,rough=.5,metal=0,coat=0,emit=0,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=lin(col) if isinstance(col,str) else col; b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal; b.inputs['Coat Weight'].default_value=coat; b.inputs['Coat Roughness'].default_value=.08
    if emit: b.inputs['Emission Color'].default_value=b.inputs['Base Color'].default_value; b.inputs['Emission Strength'].default_value=emit
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m
def bump(m,scale,strength,detail=2,dist=.002,stretch=None):
    n=m.node_tree; t=n.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=detail; b=n.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=strength; b.inputs['Distance'].default_value=dist; c=n.nodes.new('ShaderNodeTexCoord'); mp=n.nodes.new('ShaderNodeMapping')
    if stretch: mp.inputs['Scale'].default_value=stretch
    n.links.new(c.outputs['Object'],mp.inputs[0]); n.links.new(mp.outputs[0],t.inputs['Vector']); n.links.new(t.outputs[0],b.inputs['Height']); n.links.new(b.outputs[0],n.nodes['Principled BSDF'].inputs['Normal']); return t,mp
def mottle(m,a,b,scale=3,stretch=None,detail=2): # two tones of the same paint, so nothing is one flat colour
    n=m.node_tree; t=n.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=detail; r=n.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.32; r.color_ramp.elements[1].position=.68; r.color_ramp.elements[0].color=lin(a); r.color_ramp.elements[1].color=lin(b); c=n.nodes.new('ShaderNodeTexCoord'); mp=n.nodes.new('ShaderNodeMapping')
    if stretch: mp.inputs['Scale'].default_value=stretch
    n.links.new(c.outputs['Object'],mp.inputs[0]); n.links.new(mp.outputs[0],t.inputs['Vector']); n.links.new(t.outputs[0],r.inputs[0]); n.links.new(r.outputs[0],n.nodes['Principled BSDF'].inputs['Base Color']); return m
def obj(name,me,parent=None,loc=(0,0,0),m=None,smooth=True):
    o=bpy.data.objects.new(name,me); C.objects.link(o); o.location=loc; o.parent=parent
    if m: me.materials.append(m)
    if smooth and isinstance(me,bpy.types.Mesh): me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    return o
def empty(name,parent=None,loc=(0,0,0)): o=bpy.data.objects.new(name,None); C.objects.link(o); o.parent=parent; o.location=loc; return o
def grid(verts,faces,name='m'): me=bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts],[],faces); me.update(); return me
def box(name,size,loc,m,parent=None,bev=.006,rot=None):
    x,y,z=(s/2 for s in size); me=grid([(a*x,b*y,c*z) for a in(-1,1) for b in(-1,1) for c in(-1,1)],[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]); o=obj(name,me,parent,loc,m,False)
    if rot: o.rotation_euler=rot
    if bev: b=o.modifiers.new('b','BEVEL'); b.width=min(bev,min(size)*.45); b.segments=3; b.harden_normals=False
    return o
def lathe(name,prof,m,parent=None,loc=(0,0,0),n=72,rot=None):
    v=[];f=[]
    for r,z in prof: v+=[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),z) for i in range(n)]
    for k in range(len(prof)-1): f+=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for i in range(n)]
    o=obj(name,grid(v,f),parent,loc,m); 
    if rot: o.rotation_euler=rot
    return o
def tube(name,pts,r,m,parent=None,n=16,closed=False,res=10):
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'; sp=cu.splines.new('NURBS' if len(pts)>3 else 'POLY'); sp.points.add(len(pts)-1)
    for p,q in zip(sp.points,pts): p.co=(*q,1)
    sp.use_endpoint_u=True; sp.order_u=min(4,len(pts)); sp.use_cyclic_u=closed; cu.resolution_u=res; cu.bevel_depth=r; cu.bevel_resolution=n//4; cu.use_fill_caps=True; o=bpy.data.objects.new(name,cu); C.objects.link(o); o.parent=parent; cu.materials.append(m); return o
def torus(name,R,r,m,parent=None,loc=(0,0,0),rot=None,a=72,b=14):
    v=[((R+r*math.cos(2*math.pi*j/b))*math.cos(2*math.pi*i/a),(R+r*math.cos(2*math.pi*j/b))*math.sin(2*math.pi*i/a),r*math.sin(2*math.pi*j/b)) for i in range(a) for j in range(b)]
    f=[(i*b+j,((i+1)%a)*b+j,((i+1)%a)*b+(j+1)%b,i*b+(j+1)%b) for i in range(a) for j in range(b)]; o=obj(name,grid(v,f),parent,loc,m); 
    if rot: o.rotation_euler=rot
    return o
def ball(name,r,m,parent=None,loc=(0,0,0),seg=28): bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=seg//2,radius=r,location=loc); o=bpy.context.object; o.name=name; o.parent=parent; o.data.materials.append(m); o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons)); return o
YUP=Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1))) # our web files are z-up; Blender's importer assumes y-up and turns them, so turn them back
def model(name,hq=True):
    before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT,'film','assets',name+'.glb')); new=[o for o in bpy.data.objects if o not in before]; r={}
    for o in new:
        if o.type!='MESH': continue
        o.parent=None; o.matrix_world=Matrix(); o.data.transform(YUP); r[o.name.split('.')[0]]=o
        for m in o.data.materials:
            b=m and m.node_tree and m.node_tree.nodes.get('Principled BSDF')
            if b: b.inputs['Coat Weight'].default_value={'kettle':.9,'arm':.7,'chair':.25}.get(name,.0); b.inputs['Coat Roughness'].default_value=.1; m.use_backface_culling=False
    for o in new:
        if o.type!='MESH': bpy.data.objects.remove(o)
    return r
def light(kind,name,loc,target,power,col,size=.5,spread=None,parent=None):
    l=bpy.data.lights.new(name,kind); l.energy=power; l.color=lin(col)[:3]; o=bpy.data.objects.new(name,l); C.objects.link(o); o.location=loc; o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); o.parent=parent; l.use_shadow_jitter=True; o.visible_camera=False
    if kind=='AREA': l.shape='RECTANGLE'; l.size,l.size_y=(size if isinstance(size,tuple) else (size,size)); 
    if kind=='SUN': l.angle=size
    if kind in('SPOT','POINT'): l.shadow_soft_size=size
    if kind=='SPOT': l.spot_size=spread or 1; l.spot_blend=.6
    return o
def world(strength,tint=None,hdri='interior.exr'):
    w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; n=w.node_tree; e=n.nodes.new('ShaderNodeTexEnvironment'); e.image=bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'),'datafiles','studiolights','world',hdri)); b=n.nodes['Background']; b.inputs[1].default_value=strength
    if tint: x=n.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs[0].default_value=1; x.inputs[7].default_value=lin(tint); n.links.new(e.outputs[0],x.inputs[6]); n.links.new(x.outputs[2],b.inputs[0])
    else: n.links.new(e.outputs[0],b.inputs[0])
    return b
# ---------- the layout shared with the physics (app/src/sim/world.ts)
ARM=dict(x=.36,y=-.26,z=.745,shoulder=.05,upper=.30,fore=.28,cup=.098,drop=.045); CUP=(.034,.085); TRAY=(.47,.17,.33,.745); HIP=Vector((0,0,.62)); LIP=dict(shosho=Vector((.112,0,1.13)),baraka=Vector((.118,0,.995))); TIP=Vector((.07*math.cos(1),.07*math.sin(1),.15))
KEEP=dict(shosho=[((-.02,0,1.17),(-.045,0,1.29),.115),((-.07,0,.68),(-.075,0,.95),.15)]+[c for s in(1,-1) for c in(((-.075,s*.15,.935),(-.045,s*.215,.79),.062),((-.045,s*.215,.77),(.16,s*.1,.728),.045))])
class Set: pass
Z=Set()
def cup_mesh(parent,col='cream',rim='cobalt',glass=False):
    r,h=CUP; m=mat('enamel_'+col,COL[col],.22,0,1); lathe('cup',[(0,0),(.029,0),(.0325,.004),(r,.02),(r+.0012,h-.001),(r+.0008,h+.0006),(r-.0008,h+.0006),(r-.0014,h-.001),(r-.003,.02),(.028,.005),(0,.005)],m,parent); torus('rim',r,.0023,mat('rim_'+rim,COL[rim],.2,0,1),parent,(0,0,h)); return m
def arm():
    p=model('arm'); Z.base=empty('base_e',None,(ARM['x'],ARM['y'],ARM['z'])); Z.yaw=empty('yaw',Z.base); Z.up=empty('up',Z.yaw,(0,0,ARM['shoulder'])); Z.fo=empty('fo',Z.up,(0,0,ARM['upper'])); Z.ha=empty('ha',Z.fo,(0,0,ARM['fore']))
    for k,e in (('base',Z.base),('upper',Z.up),('fore',Z.fo),('hand',Z.ha)): p[k].parent=e
    Z.arm=p; Z.cup=empty('cup_e',Z.ha,(ARM['cup'],0,-ARM['drop'])); cup_mesh(Z.cup); t=mat('tea',COL['chai'],.06,0,.6); Z.tea=lathe('tea_s',[(0,0),(CUP[0]-.0032,0)],t,Z.cup,(0,0,.068)); x,y,z=TIP
    Z.straw=tube('straw',[(-.25*x,-.25*y,.008),(.02*x,.02*y,.06),(.12*x,.12*y,.105),(.24*x,.24*y,.125),(.55*x,.55*y,.135),(x,y,z)],.0034,mat('straw',COL['tomato'],.28,0,.5),Z.cup,16,res=14)
    Z.beads=[ball(f'bead{i}',.0085,mat(f'bd{i}',COL[['tomato','cream','cobalt','mustard','leaf'][i%5]],.12,0,1),None,(0,0,-9)) for i in range(14)]
def pose(q,sl=(0,0)):
    Z.yaw.rotation_euler.z=q[0]; Z.up.rotation_euler.y=q[1]; Z.fo.rotation_euler.y=q[2]; Z.ha.rotation_euler.y=q[3]; c=lambda v,a:max(-a,min(a,v)); Z.tea.rotation_euler=(c(-math.atan(sl[1]),.5),c(math.atan(sl[0]),.5),0) # needs recordings made after 22 Dec, whose lean is measured from the cup
def at(track,t,n,fps): # a recorded track, read between samples
    a=Z.__dict__.setdefault('_c',{}); k=id(track); a.setdefault(k,np.array(track,float).reshape(-1,n)); v=a[k]; f=min(max(t*fps,0),len(v)-1.001); i=int(f); return v[i]*(1-f+i)+v[i+1]*(f-i)
def play(rec,t,fps=30): pose(at(rec['q'],t,4,fps),at(rec['sl'],t,2,fps) if 'sl' in rec else (0,0))
def furniture(chair=True):
    if chair: c=model('chair'); Z.chair=c['chair']; Z.feet=c.get('feet'); feet('shosho')
    k=list(model('kettle').values())[0]; k.location=(.55,.19,.745); k.rotation_euler.z=.5; Z.kettle=k
    hx,hy,r=.17,.33,.05; P=[]; 
    for cx,cy,a0 in((hx-r,hy-r,0),(-hx+r,hy-r,90),(-hx+r,-hy+r,180),(hx-r,-hy+r,270)): P+=[(cx+r*math.cos(math.radians(a0+a)),cy+r*math.sin(math.radians(a0+a))) for a in range(0,91,10)]
    n=len(P); me=grid([(x,y,0) for x,y in P]+[(x,y,.02) for x,y in P],[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]); w=mottle(mat('wood',COL['wood'],.32,0,.35),'4A2412','84491F',9,(.35,9,1)); bump(w,40,.25,1,.001,(.3,12,1)); Z.tray=obj('tray',me,None,(TRAY[0],0,TRAY[3]-.02),w,False); b=Z.tray.modifiers.new('b','BEVEL'); b.width=.004; b.segments=3; b.limit_method='ANGLE'
    br=mat('brass',COL['brass'],.25,.95)
    for s in(-1,1): o=lathe('rail',[(0,-.17),(.009,-.17),(.009,.17),(0,.17)],br,None,(.2,s*.225,TRAY[3]-.03),24,(0,math.pi/2,0))
FEET=dict(shosho=-.0316,baraka=.0812) # how far the footplates are raised for each person, in metres, from blender/repair_check.py feet; add the cushion on top
def feet(who,seat=0):
    if getattr(Z,'feet',None): Z.feet.location.z=FEET[who]+seat
def person(who,seat=0,lean=0):
    if not hasattr(Z,who): e=empty(who+'_e'); o=list(model(who).values())[0]; o.parent=e; o.location=-HIP; setattr(Z,who,o); setattr(Z,who+'_e',e)
    e=getattr(Z,who+'_e'); e.location=HIP+Vector((0,0,seat)); e.rotation_euler.x=-math.radians(lean); return getattr(Z,who)
def place(p,seat=0,lean=0): return Matrix.Rotation(-math.radians(lean),3,'X')@(Vector(p)-HIP)+HIP+Vector((0,0,seat))
def room(sun=5.5,shaft=True):
    # floor of polished red cement, two-tone walls, and a big window on the arm's side: the light in every shot comes from there
    f=mottle(mat('floor',COL['floor'],.22,0,.5),'6E2A1E','9A4130',2.2); bump(f,60,.05,1,.002); obj('floor',grid([(-1.6,-2.02,0),(7,-2.02,0),(7,6,0),(-1.6,6,0)],[(0,1,2,3)]),None,(0,0,0),f,False)
    wl=mottle(mat('plaster',COL['wall'],.8),'E3C893','F0DBB2',1.6); bump(wl,22,.18,1,.004); dd=mottle(mat('dado',COL['dado'],.3,0,.4),'17544F','23756E',2.5); bump(dd,26,.08,1,.003); cb=mat('blue',COL['cobalt'],.3,0,.5); cr=mat('cream',COL['cream'],.4,0,.3); wx,wy=-1.25,-1.9
    box('wall_b',(.1,8,3.2),(wx-.05,2,1.02+1.6),wl,None,0); box('dado_b',(.12,8,1.02),(wx-.05,2,.51),dd,None,.004); box('rail_b',(.03,8,.04),(wx+.015,2,1.03),cb); box('skirt_b',(.03,8,.1),(wx+.015,2,.05),mat('skirt','4A1C12',.4))
    x0,x1,z0,z1=-.55,1.25,1.0,2.35 # window opening in the side wall
    for nm,xa,xb,za,zb,m in(('l',wx-.1,x0,1.02,4.2,wl),('r',x1,7,1.02,4.2,wl),('t',x0,x1,z1,4.2,wl)): box('wall_'+nm,(xb-xa,.12,zb-za),((xa+xb)/2,wy-.06,(za+zb)/2),m,None,0)
    box('dado_s',(7-wx,.14,1.02),((7+wx)/2,wy-.06,.51),dd,None,.004); box('rail_l',(x0-wx,.03,.04),((x0+wx)/2,wy+.02,1.03),cb); box('rail_r',(7-x1,.03,.04),((7+x1)/2,wy+.02,1.03),cb); box('sill',(x1-x0+.16,.26,.045),((x0+x1)/2,wy-.02,z0-.0),cr)
    for x in(x0,(x0*2+x1)/3,(x0+x1*2)/3,x1): box('mull',(.045,.07,z1-z0),(x,wy-.05,(z0+z1)/2),cb)
    for z in(z0+.03,(z0+z1)/2+.12,z1): box('trans',(x1-x0,.06,.04),((x0+x1)/2,wy-.05,z),cb)
    g=bpy.data.materials.new('sky'); g.use_nodes=True; n=g.node_tree; e=n.nodes.new('ShaderNodeEmission'); gp=n.nodes.new('ShaderNodeNewGeometry'); sz=n.nodes.new('ShaderNodeSeparateXYZ'); n.links.new(gp.outputs['Position'],sz.inputs[0])
    def tex(sc,det): q=n.nodes.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value=sc; q.inputs['Detail'].default_value=det; n.links.new(gp.outputs['Position'],q.inputs['Vector']); return q.outputs[0]
    def mth(k,a,b,c=False):
        q=n.nodes.new('ShaderNodeMath'); q.operation=k; q.use_clamp=c
        for i_,v_ in enumerate((a,b)): setattr(q.inputs[i_],'default_value',v_) if isinstance(v_,(int,float)) else n.links.new(v_,q.inputs[i_])
        return q.outputs[0]
    # a garden: leaves in sun and shade, a ragged hedge line, pale morning sky above it
    lr=n.nodes.new('ShaderNodeValToRGB'); le=lr.color_ramp.elements; le[0].position=.32; le[0].color=lin('17381F'); le[1].position=.74; le[1].color=lin('F4E58A'); le.new(.48).color=lin('2E6E33'); le.new(.60).color=lin('86B24C'); n.links.new(tex(3.1,2),lr.inputs[0])
    up_=mth('MULTIPLY',mth('SUBTRACT',mth('ADD',sz.outputs['Z'],mth('MULTIPLY',tex(1.3,3),1.8)),2.75),2.2,True); r=n.nodes.new('ShaderNodeMix'); r.data_type='RGBA'; r.inputs[7].default_value=lin('DDEBE0'); n.links.new(up_,r.inputs[0]); n.links.new(lr.outputs[0],r.inputs[6])
    tn=n.nodes.new('ShaderNodeMix'); tn.data_type='RGBA'; tn.blend_type='MULTIPLY'; tn.inputs[0].default_value=1; tn.inputs[7].default_value=(1,1,1,1); Z.skyt=tn.inputs[7]; n.links.new(r.outputs[2],tn.inputs[6]); n.links.new(tn.outputs[2],e.inputs[0]); e.inputs[1].default_value=1.25; Z.sky=e.inputs[1]; n.links.new(e.outputs[0],n.nodes['Material Output'].inputs[0]); s=obj('garden',grid([(-3,-4.2,-.5),(5,-4.2,-.5),(5,-4.2,5),(-3,-4.2,5)],[(3,2,1,0)]),None,(0,0,0),g,False); s.visible_shadow=False
    # a shelf of enamel cups, a plant, a woven mat
    box('shelf',(.2,1.1,.03),(wx+.1,.95,1.52),mottle(mat('shelfw','5A3018',.45),'4A2412','7A4526',8,(8,.4,1)))
    for i,c in enumerate(('cobalt','tomato','cream','leaf','mustard')): e=empty('sc',None,(wx+.1,.55+i*.2,1.535)); e.scale=(1.25,)*3; cup_mesh(e,c,'cream' if c!='cream' else 'cobalt')
    pt=mat('clay','A5482A',.8); lathe('pot',[(0,0),(.12,0),(.17,.27),(.185,.27),(.185,.3),(.15,.3),(.14,.26),(0,.26)],pt,None,(-.82,-1.2,0)); lf=mottle(mat('leafm',COL['leaf'],.35,0,.3,Transmission_Weight=0),'14532F','2F9361',5)
    for i in range(15):
        L=.42+.05*(i%5); v=[];fc=[]
        for a in range(13): u=a/12; w=.085*math.sin(math.pi*u**.8)*(1.05-u*.4); v+=[(-w,L*u,-.42*L*u*u*2+.03),(0,L*u,-.42*L*u*u*2),(w,L*u,-.42*L*u*u*2+.03)]
        for a in range(12): fc+=[(a*3,a*3+1,a*3+4,a*3+3),(a*3+1,a*3+2,a*3+5,a*3+4)]
        o=obj('leaf',grid(v,fc),None,(-.82,-1.2,.28+.03*(i%4)),lf); o.rotation_euler=(1.25-.25*(i%3),0,i*2.4)
    Z.sun=light('SUN','sun',(1.9,-3.4,2.9),(.05,0,.85),sun,'FFD6A0',.02); Z.key=light('AREA','key',(.45,-1.78,1.75),(.1,0,1.05),46,'FFE2B8',(1.7,1.25)); Z.fill=light('AREA','fill',(2.1,1.7,1.9),(.05,0,1.0),24,'FFE9D2',1.8); Z.back=light('AREA','back',(-.9,1.3,2.3),(0,0,1.1),14,'CFE0FF',.9); Z.bg=world(.24)
    if shaft: # a little haze, so the sun shows in the air
        v=bpy.data.materials.new('haze'); v.use_nodes=True; n=v.node_tree; n.nodes.remove(n.nodes['Principled BSDF']); p=n.nodes.new('ShaderNodeVolumeScatter'); p.inputs['Density'].default_value=.022; p.inputs['Anisotropy'].default_value=.55; p.inputs['Color'].default_value=lin('FFEBCB'); n.links.new(p.outputs[0],n.nodes['Material Output'].inputs['Volume']); Z.haze=box('haze',(6,3.8,3.4),(1.8,.0,1.7),v,None,0); Z.haze.hide_render=CY and not PART.get('haze')
def dust(n=320,lo=(-.8,-1.5,.7),hi=(1.5,1.1,2.0),r=.0006,power=2.2,seed=3):
    rng=np.random.default_rng(seed); Z.dp=rng.uniform(lo,hi,(n,3)); Z.dv=rng.normal(0,.012,(n,3)); Z.dr=r*rng.uniform(.5,1.6,n); Z.dph=rng.uniform(0,6.28,(n,3)); Z.dlo,Z.dhi=np.array(lo),np.array(hi)
    o=np.array([(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)],float); F=[(0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)]; Z.do=o; me=grid(np.zeros((n*6,3)),[tuple(k*6+i for i in f) for k in range(n) for f in F]); m=bpy.data.materials.new('dust'); m.use_nodes=True; e=m.node_tree.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=lin('FFDFAA'); e.inputs[1].default_value=power; m.node_tree.links.new(e.outputs[0],m.node_tree.nodes['Material Output'].inputs[0]); Z.dust=obj('dust',me,None,(0,0,0),m,False); Z.dust.visible_shadow=False
def dust_at(t):
    p=Z.dp+Z.dv*t+.012*np.sin(Z.dph+t*.55)+np.array([0,0,-.006])*t; p=Z.dlo+np.mod(p-Z.dlo,Z.dhi-Z.dlo); v=(p[:,None]+Z.do[None]*Z.dr[:,None,None]).reshape(-1,3); Z.dust.data.vertices.foreach_set('co',v.ravel().astype('f')); Z.dust.data.update()
def steam(parent,loc,w=.05,h=.22,power=1.2,n=3):
    m=bpy.data.materials.new('steam'); m.use_nodes=True; m.surface_render_method='BLENDED'; T=m.node_tree; N=T.nodes; L=T.links; tc=N.new('ShaderNodeTexCoord'); sep=N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['UV'],sep.inputs[0]); mp=N.new('ShaderNodeMapping'); L.new(tc.outputs['UV'],mp.inputs[0]); oi=N.new('ShaderNodeObjectInfo'); ns=N.new('ShaderNodeTexNoise'); ns.noise_dimensions='4D'; ns.inputs['Scale'].default_value=3.1; ns.inputs['Detail'].default_value=3; ns.inputs['Distortion'].default_value=.9; L.new(mp.outputs[0],ns.inputs['Vector']); add=N.new('ShaderNodeMath'); add.operation='MULTIPLY_ADD'; add.inputs[1].default_value=40; L.new(oi.outputs['Random'],add.inputs[0]); L.new(add.outputs[0],ns.inputs['W'])
    r=N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.47; r.color_ramp.elements[1].position=.78; L.new(ns.outputs[0],r.inputs[0])
    ex=N.new('ShaderNodeMath'); ex.operation='MULTIPLY'; # soft on every side
    def curve(sock,pts): q=N.new('ShaderNodeValToRGB'); q.color_ramp.interpolation='EASE'; e=q.color_ramp.elements; e[0].position,e[0].color=pts[0][0],(pts[0][1],)*3+(1,); e[1].position,e[1].color=pts[-1][0],(pts[-1][1],)*3+(1,); [setattr(e.new(a),'color',(b,)*3+(1,)) for a,b in pts[1:-1]]; L.new(sock,q.inputs[0]); return q.outputs[0]
    L.new(curve(sep.outputs[0],[(0,0),(.5,1),(1,0)]),ex.inputs[0]); L.new(curve(sep.outputs[1],[(0,0),(.3,1),(.55,.6),(1,0)]),ex.inputs[1]); f=N.new('ShaderNodeMath'); f.operation='MULTIPLY'; L.new(ex.outputs[0],f.inputs[0]); L.new(r.outputs[0],f.inputs[1]); g=N.new('ShaderNodeMath'); g.operation='MULTIPLY'; g.inputs[1].default_value=.3; L.new(f.outputs[0],g.inputs[0])
    em=N.new('ShaderNodeEmission'); em.inputs[0].default_value=lin('FFF1D8'); em.inputs[1].default_value=power; tr=N.new('ShaderNodeBsdfTransparent'); mx=N.new('ShaderNodeMixShader'); L.new(g.outputs[0],mx.inputs[0]); L.new(tr.outputs[0],mx.inputs[1]); L.new(em.outputs[0],mx.inputs[2]); L.new(mx.outputs[0],N['Material Output'].inputs[0]); e=empty('steam_e',None); e.location=loc; Z.steams=getattr(Z,'steams',[])+[(e,parent,Vector(loc),mp,add)]
    for i in range(n):
        me=grid([(-w,0,0),(w,0,0),(w*1.7,0,h),(-w*1.7,0,h)],[(0,1,2,3)]); u=me.uv_layers.new(); [setattr(u.data[k],'uv',v) for k,v in enumerate([(0,0),(1,0),(1,1),(0,1)])]; o=obj('steam',me,e,((i-(n-1)/2)*w*.4,(i-1)*.004,0),m,False); o.visible_shadow=False
def steam_at(t):
    for e,p,loc,mp,add in getattr(Z,'steams',[]):
        c=(p.matrix_world@loc) if p else loc; e.location=c; d=Z.cam.matrix_world.translation-c; e.rotation_euler=(0,0,math.atan2(d.y,d.x)+math.pi/2); mp.inputs['Location'].default_value=(.06*math.sin(t*.7),-t*.33,0); add.inputs[2].default_value=t*.22
# ---------- camera
cd=bpy.data.cameras.new('cam'); Z.cam=bpy.data.objects.new('cam',cd); C.objects.link(Z.cam); S.camera=Z.cam; cd.sensor_width=36; cd.clip_start=.02
def shoot(eye,target,lens=50,focus=None,f=2.8,t=0,shake=1,roll=0,shift=(0,0)):
    n=lambda k,a:a*shake*(math.sin(t*.83+k*2.1)+.6*math.sin(t*1.71+k*4.7)+.3*math.sin(t*3.1+k))/1.9; e=Vector(eye)+Vector((n(1,.003),n(2,.003),n(3,.0025))); q=(Vector(target)+Vector((n(4,.0016),n(5,.0016),n(6,.0016)))-e).to_track_quat('-Z','Y'); Z.cam.location=e; Z.cam.rotation_mode='QUATERNION'; Z.cam.rotation_quaternion=q@Quaternion((0,0,1),roll); cd.lens=lens; cd.shift_x,cd.shift_y=shift; cd.dof.use_dof=f is not None
    if f: cd.dof.aperture_fstop=f; cd.dof.aperture_blades=7; cd.dof.focus_distance=max(.05,(Vector(focus if focus is not None else target)-e).dot(q@Vector((0,0,-1))))
TRACK={}; Z.pts={}
def track(name,p,fr): # where a point lands on the picture, for the titles that follow it
    Z.pts[name]=(Vector(p).copy(),fr)
def project(): # after the camera has moved for this frame
    for k,(p,fr) in Z.pts.items(): v=world_to_camera_view(S,Z.cam,p); TRACK.setdefault(k,{})[fr]=[round(v.x*1920,1),round((1-v.y)*1080,1),round(v.z,3)]
    Z.pts={}
# ---------- the shots: build once, then set every frame from its time
exec(open(os.path.join(ROOT,'blender','film_shots.py'),encoding='utf-8').read())
build,frame_=SHOTS[SHOT]; build()
def frame(t): frame_(t); upd(); project()
if CY: # glowing lines and dust are pictures of light, not lamps
    for m in bpy.data.materials:
        if m.node_tree and any(x.type=='EMISSION' for x in m.node_tree.nodes) and m.name!='sky': m.cycles.emission_sampling='NONE'
n=int(round((SH[SHOT]['end']-SH[SHOT]['start'])*FPS)) if SHOT in SH else 3; a,b,st=(int(A[1]),int(A[2]),int(A[3]) if len(A)>3 else 1) if len(A)>2 else (0,n-1,1); LIST=[int(x) for x in A[1].split(',')] if len(A)==2 else range(a,b+1,st); OUT=os.environ.get('OUT') or os.path.join(ROOT,'film','out','shots',SHOT); os.makedirs(OUT,exist_ok=True); print('SHOT',SHOT,'frames',n,flush=True)
if PART:
    os.makedirs('frames',exist_ok=True)
    def pre(sc,dg=None): f=sc.frame_current; frame(f/FPS); json.dump({k:v[f] for k,v in TRACK.items() if f in v},open(f'frames/{f:05d}.json','w'))
    S.frame_start,S.frame_end=0,n-1; bpy.app.handlers.frame_change_pre.append(pre); LIST=[]
    if PART.get('points'):
        for f in PART['list']: pre(type('F',(),{'frame_current':f}))
        print('POINTS',SHOT,len(PART['list']),flush=True); os._exit(0)
elif len(A)==2: # single looks
    for i in LIST: t0=time.time(); frame(i/FPS); S.render.filepath=os.path.join(OUT,f'{i:04d}.png'); bpy.ops.render.render(write_still=True); print(f'F {SHOT} {i} {time.time()-t0:.1f}s',flush=True)
else: # a run of frames in one go, so the scene is kept between frames. Finished frames are skipped, so a stopped render can carry on.
    clock=[time.time()]
    def pre(sc,dg=None): frame(sc.frame_current/FPS)
    def wrote(sc,dg=None): t=time.time(); print(f'F {SHOT} {sc.frame_current} {t-clock[0]:.1f}s',flush=True); clock[0]=t
    bpy.app.handlers.frame_change_pre.append(pre); bpy.app.handlers.render_write.append(wrote); S.frame_start,S.frame_end,S.frame_step=a,b,st; S.render.use_overwrite=False; S.render.filepath=os.path.join(OUT,'####.png'); bpy.ops.render.render(animation=True)
    if not os.environ.get('NOTRACK') and st==1 and len(LIST)==n:
        TRACK.clear(); bpy.app.handlers.frame_change_pre.clear(); Z.beads and None
        for i in LIST: frame(i/FPS)
if TRACK and len(LIST)==n: json.dump(TRACK,open(os.path.join(ROOT,'film','data',f'track-{SHOT}.json'),'w'))
