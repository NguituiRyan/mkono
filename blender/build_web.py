# Turns one design into a small web model. blender -b -P build_web.py -- <arm|chair|shosho|baraka|kettle>
# Uses models/meshy/<name>.glb when it is there (the Meshy model), otherwise my own Blender design with its colours baked in.
import bpy, sys, os, math, bmesh
from mathutils import Vector, Matrix
name=sys.argv[-1]; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); src=os.path.join(os.environ.get('SRC') or os.path.join(ROOT,'models','meshy'),name+'.glb'); MESHY=os.path.exists(src)
FACES={'arm':36000,'chair':38000,'shosho':26000,'baraka':20000,'kettle':20000}[name]
if os.environ.get('HQ'): FACES={'arm':150000,'chair':140000,'shosho':80000,'baraka':80000,'kettle':90000}[name] # for the film
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def only(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
def decimate(o,n):
    t=tris(o)
    if t>n: only(o); m=o.modifiers.new('d','DECIMATE'); m.ratio=n/t; bpy.ops.object.modifier_apply(modifier='d')
def bounds(o): v=[o.matrix_world@x.co for x in o.data.vertices]; return Vector([min(p[i] for p in v) for i in range(3)]),Vector([max(p[i] for p in v) for i in range(3)])
if MESHY:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src); ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
    for o in ms: only(o); bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM'); bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in ms]; bpy.context.view_layer.objects.active=ms[0]
    if len(ms)>1: bpy.ops.object.join()
    o=bpy.context.object
else:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT,'blender','ref',name+'.blend')); S=bpy.context.scene
    keep=[o for o in S.objects if o.type in('MESH','CURVE') and o.location.z>-10]
    for o in [o for o in S.objects if o not in keep]: bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in keep]; bpy.context.view_layer.objects.active=keep[0]; bpy.ops.object.make_single_user(object=True,obdata=True); bpy.ops.object.convert(target='MESH')
    # share the face budget fairly: every part keeps at least a little
    parts=[o for o in bpy.context.selected_objects]
    if name=='arm': # which moving part each piece belongs to: 0 base, 1 upper, 2 fore, 3 hand
        for o in parts:
            p,q=bounds(o); c=(p+q)/2; JZ=(.05,.35,.63); near=[n for n,z in enumerate(JZ) if abs(c.z-z)<.004]; t=3 if c.x>.06 or(c.x>.02 and abs(c.z-.63)<.004) else near[0]+1 if near else sum(c.z>z for z in JZ)
            o.data.attributes.new('part','INT','FACE').data.foreach_set('value',[t]*len(o.data.polygons))
    total=sum(tris(o) for o in parts)
    for o in parts: decimate(o,max(60,int(FACES*tris(o)/total)))
    # colours: one vertex colour layer. Plain paint is copied over; printed cloth is baked from its pattern on a finer mesh.
    S.render.engine='CYCLES'; S.cycles.samples=1; S.cycles.device='CPU'
    for o in parts:
        only(o); m=o.data.materials[0]; b=m.node_tree.nodes['Principled BSDF']; ca=o.data.color_attributes.new('Col','FLOAT_COLOR','POINT'); o.data.color_attributes.active_color=ca
        if b.inputs['Base Color'].is_linked:
            sub=o.modifiers.new('s','SUBSURF'); sub.subdivision_type='SIMPLE'; sub.levels=1; bpy.ops.object.modifier_apply(modifier='s'); bpy.ops.object.bake(type='DIFFUSE',pass_filter={'COLOR'},target='VERTEX_COLORS')
        else:
            c=b.inputs['Base Color'].default_value
            for d in ca.data: d.color=(c[0],c[1],c[2],1)
        o['rough']=b.inputs['Roughness'].default_value; o['metal']=b.inputs['Metallic'].default_value
    # one material per finish (metal or not), tinted by vertex colour
    fin={}
    for o in parts:
        k='metal' if o['metal']>.5 else 'gloss' if o['rough']<.3 else 'matt'
        if k not in fin:
            q=bpy.data.materials.new('web_'+k); q.use_nodes=True; n=q.node_tree; p=n.nodes['Principled BSDF']; a=n.nodes.new('ShaderNodeVertexColor'); a.layer_name='Col'; n.links.new(a.outputs['Color'],p.inputs['Base Color']); p.inputs['Metallic'].default_value={'metal':.9,'gloss':0,'matt':0}[k]; p.inputs['Roughness'].default_value={'metal':.32,'gloss':.24,'matt':.7}[k]; fin[k]=q
        o.data.materials.clear(); o.data.materials.append(fin[k])
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in parts]; bpy.context.view_layer.objects.active=parts[0]; bpy.ops.object.join(); o=bpy.context.object; bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
S=bpy.context.scene
if MESHY:  # fit Meshy's model onto the design it came from: same height, same footprint, facing +x
    only(o); o.data.transform(Matrix.Rotation(math.radians(float(os.environ.get('YAW') or {'kettle':180}.get(name,90))),4,'Z')) # Meshy models face -y; the scene faces +x
    # Meshy centres every model on itself, so put it back where the design stood: measure the design first
    with bpy.data.libraries.load(os.path.join(ROOT,'blender','ref',name+'.blend')) as (f,t): t.objects=f.objects
    ref=[q for q in t.objects if q and q.type in('MESH','CURVE') and q.location.z>-10]; [S.collection.objects.link(q) for q in ref]; bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); pts=[]
    for q in ref: e=q.evaluated_get(dg); m=e.to_mesh(); pts+=[q.matrix_world@v.co for v in m.vertices]; e.to_mesh_clear()
    lo=Vector([min(v[i] for v in pts) for i in range(3)]); hi=Vector([max(v[i] for v in pts) for i in range(3)]); print('DESIGN size',[round(v,3) for v in hi-lo],'z',round(lo.z,4),round(hi.z,4)); [bpy.data.objects.remove(q) for q in ref]; TARGET=(lo.z,hi.z)
    a,b=bounds(o); k=(TARGET[1]-TARGET[0])/(b.z-a.z); o.scale=(k,k,k); bpy.ops.object.transform_apply(scale=True); a,b=bounds(o); print('MESHY size',[round(v,3) for v in(b-a)],'tris',tris(o))
    cx=(a.x+b.x)/2-(lo.x+hi.x)/2; cy=(a.y+b.y)/2-(lo.y+hi.y)/2
    if name=='arm': foot=[v.co for v in o.data.vertices if v.co.z<a.z+.08]; cx=(min(v.x for v in foot)+max(v.x for v in foot))/2; cy=(min(v.y for v in foot)+max(v.y for v in foot))/2 # the round foot turns about the origin
    o.location=(-cx,-cy,TARGET[0]-a.z); bpy.ops.object.transform_apply(location=True)
    if name!='arm': decimate(o,FACES) # the arm is cut at full detail first
    for img in bpy.data.images:
        if max(img.size)>1024 and not os.environ.get('HQ'): img.scale(1024,1024)
if name=='arm':  # cut at the joints; each barrel belongs to the part that turns with it
    J=[(.05,.0425,.049),(.35,.0365,.044),(.63,.0295,.039)]; me=o.data; tag=[0]*len(me.polygons)
    if 'part' in me.attributes: me.attributes['part'].data.foreach_get('value',tag)
    else: # a Meshy model is one skin, so decide face by face. Joint height, barrel radius, where its end caps start (all measured on the Meshy arm), lowest point that turns
        M=[(.0482,.0435,.0425,.0185),(.3514,.0356,.0392,.3),(.6306,.0288,.0365,.6047)]
        for i,p in enumerate(me.polygons):
            c=p.center; t=0
            for n,(z,r,cap,low) in enumerate(M):
                h=math.hypot(c.x,c.z-z)
                if c.z>z or(c.z>low and h<r*1.05 and(abs(c.y)>cap or c.z>z-.6*r)): t=n+1
            tag[i]=3 if(c.x>.04 and c.z>.5)or(c.x>.034 and c.z>.6)or(c.x>.02 and c.z>.6065) else t
    outs=[]
    for t,(nm,z) in enumerate([('base',0),('upper',.05),('fore',.35),('hand',.63)]):
        d=o.copy(); d.data=o.data.copy(); S.collection.objects.link(d); bm=bmesh.new(); bm.from_mesh(d.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm,geom=[f for f in bm.faces if tag[f.index]!=t],context='FACES'); bm.to_mesh(d.data); bm.free(); d.name=nm; d.data.transform(Matrix.Translation((0,0,-z)))
        if MESHY:
            decimate(d,int(FACES*(.14,.3,.3,.26)[t]))
            if not t: # close the top of the foot, where the first barrel was cut out of it
                q=bpy.data.materials.new('foot'); q.use_nodes=True; b=q.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.8,.68,.5,1); b.inputs['Roughness'].default_value=.35
                bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.052,depth=.006,location=(0,0,.0155)); q0=bpy.context.object; q0.data.materials.append(q); bpy.ops.object.transform_apply(location=True); bpy.ops.object.select_all(action='DESELECT'); q0.select_set(True); d.select_set(True); bpy.context.view_layer.objects.active=d; bpy.ops.object.join()
            if t: # a brass core inside the barrel, so that bending never shows the hole left by the cut
                z0,r=M[t-1][:2]; q=bpy.data.materials.get('core') or bpy.data.materials.new('core'); q.use_nodes=True; b=q.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.5,.31,.085,1); b.inputs['Metallic'].default_value=.9; b.inputs['Roughness'].default_value=.34
                bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=(r if t<3 else .0262)*.975,depth=2*(.04,.034,.05)[t-1],location=(0,0,z0-z),rotation=(math.pi/2,0,0)); q0=bpy.context.object; bpy.ops.object.shade_smooth_by_angle(); q0.data.materials.append(q); bpy.ops.object.transform_apply(location=True,rotation=True,scale=True); bpy.ops.object.select_all(action='DESELECT'); q0.select_set(True); d.select_set(True); bpy.context.view_layer.objects.active=d; bpy.ops.object.join()
        outs.append(d)
    bpy.data.objects.remove(o); bpy.ops.object.select_all(action='DESELECT'); [q.select_set(True) for q in outs]
else: only(o); o.name=name
if name=='arm' and os.environ.get('CHECK'): # stand-in test: its materials say which part each face should be in
    n=[[0]*4 for _ in range(4)]
    for t,q in enumerate(outs):
        for f in q.data.polygons: n[int(q.data.materials[f.material_index].name[1])][t]+=f.area*1e4
    print('CUT area cm2, rows=true part, columns=cut into:',[[round(v,1) for v in w] for w in n])
out=os.path.join(os.environ.get('OUT') or os.path.join(ROOT,'app','public','models'),name+'.glb')
bpy.ops.export_scene.gltf(filepath=out,export_format='GLB',use_selection=True,export_yup=False,export_apply=True,export_vertex_color='ACTIVE' if not MESHY else 'NONE',export_image_format='WEBP' if MESHY else 'AUTO',export_draco_mesh_compression_enable=False)
print('WEB',name,'from','Meshy' if MESHY else 'Blender design','tris',sum(tris(q) for q in bpy.context.selected_objects),'KB',os.path.getsize(out)//1024)
