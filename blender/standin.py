# Test only: exports my own design the way Meshy would (one skin, centred, facing -y, its own scale) so build_web.py can be checked.
# blender -b -P standin.py -- <name> <folder>
import bpy, os, sys, math
from mathutils import Vector, Matrix
name,dst=sys.argv[-2:]; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT,'blender','ref',name+'.blend')); S=bpy.context.scene
keep=[o for o in S.objects if o.type in('MESH','CURVE') and o.location.z>-10]; [bpy.data.objects.remove(o) for o in list(S.objects) if o not in keep]
bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in keep]; bpy.context.view_layer.objects.active=keep[0]; bpy.ops.object.make_single_user(object=True,obdata=True); bpy.ops.object.convert(target='MESH'); parts=list(bpy.context.selected_objects); mats=[bpy.data.materials.new('p%d'%i) for i in range(4)]
for o in parts:
    v=[o.matrix_world@x.co for x in o.data.vertices]; c=Vector([(min(p[i] for p in v)+max(p[i] for p in v))/2 for i in range(3)]); JZ=(.05,.35,.63); near=[n for n,z in enumerate(JZ) if abs(c.z-z)<.004]
    t=0 if name!='arm' else 3 if c.x>.06 or(c.x>.02 and abs(c.z-.63)<.004) else near[0]+1 if near else sum(c.z>z for z in JZ); o.data.materials.clear(); o.data.materials.append(mats[t]); o.data.polygons.foreach_set('material_index',[0]*len(o.data.polygons))
bpy.ops.object.join(); o=bpy.context.object; bpy.ops.object.transform_apply(location=True,rotation=True,scale=True); o.data.transform(Matrix.Rotation(-math.pi/2,4,'Z')); v=[x.co for x in o.data.vertices]; lo=Vector([min(p[i] for p in v) for i in range(3)]); hi=Vector([max(p[i] for p in v) for i in range(3)])
o.data.transform(Matrix.Scale(1.9/max(hi-lo),4)@Matrix.Translation(-(lo+hi)/2)); bpy.ops.export_scene.gltf(filepath=os.path.join(dst,name+'.glb'),export_format='GLB',use_selection=True)
