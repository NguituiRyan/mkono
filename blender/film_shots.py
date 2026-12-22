# One pair of functions per shot: build the scene once, then set it for any time t (seconds into the shot). Read by film.py.
tipw=lambda:Z.cup.matrix_world@TIP
def upd(): bpy.context.view_layer.update()
def nodes(m): return m.node_tree.nodes,m.node_tree.links
def scan(objs,axis='Z',flip=False,glow='8FE3FF',width=.022,wob=.012,wire=False):
    # wire: the bare design, under a cool edge of light with a hint of its mesh
    """Hide everything past a moving line, with a bright edge. Each object carries its own line in ob['cut']."""
    for m in {m for o in objs for m in o.data.materials if m}:
        N,L=nodes(m); out=next(n for n in N if n.type=='OUTPUT_MATERIAL' and n.is_active_output); src=out.inputs[0].links[0].from_socket; a=N.new('ShaderNodeAttribute'); a.attribute_type='OBJECT'; a.attribute_name='cut'; g=N.new('ShaderNodeNewGeometry'); sp=N.new('ShaderNodeSeparateXYZ'); L.new(g.outputs['Position'],sp.inputs[0]); ns=N.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=28; L.new(g.outputs['Position'],ns.inputs['Vector'])
        def op(k,x,y,z=None):
            q=N.new('ShaderNodeMath'); q.operation=k
            for i,v in enumerate((x,y,z)):
                if v is None: continue
                if isinstance(v,(int,float)): q.inputs[i].default_value=v
                else: L.new(v,q.inputs[i])
            return q.outputs[0]
        d=op('SUBTRACT',a.outputs['Fac'],sp.outputs[axis]); d=op('MULTIPLY',d,-1.0) if flip else d; d=op('ADD',d,op('MULTIPLY',op('SUBTRACT',ns.outputs[0],.5),wob)); vis=op('GREATER_THAN',d,0.0); e=op('POWER',op('MAXIMUM',op('SUBTRACT',1.0,op('DIVIDE',d,width)),0.0),2.0); e=op('MULTIPLY',e,op('LESS_THAN',d,width))
        em=N.new('ShaderNodeEmission'); em.inputs[0].default_value=lin(glow); L.new(op('MULTIPLY',e,9.0),em.inputs[1]); ad=N.new('ShaderNodeAddShader'); L.new(src,ad.inputs[0]); L.new(em.outputs[0],ad.inputs[1])
        if wire: w=N.new('ShaderNodeWireframe'); w.inputs[0].default_value=.0005; lw=N.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.42; we=N.new('ShaderNodeEmission'); we.inputs[0].default_value=lin('7FB4FF'); L.new(op('ADD',op('MULTIPLY',op('POWER',lw.outputs['Facing'],2.2),1.5),op('MULTIPLY',w.outputs[0],.16)),we.inputs[1]); wa=N.new('ShaderNodeAddShader'); L.new(src,wa.inputs[0]); L.new(we.outputs[0],wa.inputs[1]); L.new(wa.outputs[0],ad.inputs[0])
        tr=N.new('ShaderNodeBsdfTransparent'); mx=N.new('ShaderNodeMixShader'); L.new(vis,mx.inputs[0]); L.new(tr.outputs[0],mx.inputs[1]); L.new(ad.outputs[0],mx.inputs[2]); L.new(mx.outputs[0],out.inputs[0])
    cut(objs,99)
def cut(objs,v):
    for o in objs: (o.get('cut')!=float(v)) and (o.__setitem__('cut',float(v)),o.update_tag(refresh={'OBJECT'}))
def hide(objs,b):
    for o in objs: o.hide_render!=b and setattr(o,'hide_render',b)
def glowmat(name,col,power,rim=2.2,base=.03): # light with no surface: brighter where it turns away from you
    m=bpy.data.materials.new(name); m.use_nodes=True; m.surface_render_method='BLENDED'; N,L=nodes(m); N.remove(N['Principled BSDF']); lw=N.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.5; p=N.new('ShaderNodeMath'); p.operation='POWER'; p.inputs[1].default_value=rim; L.new(lw.outputs['Facing'],p.inputs[0]); k=N.new('ShaderNodeMath'); k.operation='MULTIPLY_ADD'; k.inputs[1].default_value=power; k.inputs[2].default_value=base*power; L.new(p.outputs[0],k.inputs[0]); e=N.new('ShaderNodeEmission'); e.inputs[0].default_value=lin(col); L.new(k.outputs[0],e.inputs[1]); t=N.new('ShaderNodeBsdfTransparent'); a=N.new('ShaderNodeAddShader'); L.new(t.outputs[0],a.inputs[0]); L.new(e.outputs[0],a.inputs[1]); L.new(a.outputs[0],N['Material Output'].inputs[0]); return m,k
def dim(m,k0): m[1].inputs[1].default_value=k0; m[1].inputs[2].default_value=k0*.03
def capsule(a,b,r,m,n=48,k=12):
    a,b=Vector(a),Vector(b); h=(b-a).length; prof=[(r*math.cos(x),-r*math.sin(x)) for x in[math.pi/2*(1-i/k) for i in range(k+1)]]+[(r*math.cos(x),h+r*math.sin(x)) for x in[math.pi/2*i/k for i in range(k+1)]]; prof[0]=(1e-5,-r); prof[-1]=(1e-5,h+r); o=lathe('ghost',prof,m,None,a,n); o.rotation_mode='QUATERNION'; o.rotation_quaternion=Vector((0,0,1)).rotation_difference(b-a); o.visible_shadow=False; return o
def ghost(col='4FA8FF'): Z.gm=glowmat('ghost',col,1.1,2.6,.05); Z.ghosts=[capsule(a,b,r,Z.gm[0]) for a,b,r in KEEP['shosho']]
def ring(col='F2A81D',power=9): m=bpy.data.materials.new('ring'); m.use_nodes=True; N,L=nodes(m); e=N.new('ShaderNodeEmission'); e.inputs[0].default_value=lin(col); e.inputs[1].default_value=power; L.new(e.outputs[0],N['Material Output'].inputs[0]); o=torus('lipring',.017,.0021,m,None,LIP['shosho'],(0,math.pi/2,0),48,10); o.visible_shadow=False; return o
def night(k): # 0 = morning, 1 = lights down for the practice
    Z.sky.default_value=1.25*(1-k)+.05*k; Z.skyt.default_value=(1-.85*k,1-.6*k,1+.8*k,1); Z.fill.data.color=mixv(lin('FFE9D2')[:3],lin('9DBCFF')[:3],k); Z.sun.data.energy=5.5*(1-k); Z.key.data.energy=46*(1-k)+3*k; Z.fill.data.energy=24*(1-k)+4.5*k; Z.back.data.energy=14*(1-k)+22*k; Z.back.data.color=lin('CFE0FF' if k<.5 else '7FB2FF')[:3]; Z.bg.inputs[1].default_value=.24*(1-k)+.06*k
def spout(): v=max((Z.kettle.matrix_world@x.co for x in Z.kettle.data.vertices),key=lambda p:(p-Vector((.55,.19,p.z))).length if p.z>.85 else 0); return v
say=lambda s,i,k:SH[s]['say'][i][k]

# ---- open: the straw reaching their lips, then the whole arm at work
def b_open(): room(); furniture(); arm(); person('shosho'); dust(); upd(); steam(Z.cup,(0,0,.08),.03,.16,1.4); steam(None,spout(),.03,.2,1.1)
def f_open(t):
    T=4.07
    if t<4.3: k=ease(t/4.3*.8+.1); play(RUN['open'],T-1.15+out3(t/3.4)*1.2); upd(); tip=tipw(); shoot(mixv((1.02,.70,1.21),(.84,.59,1.17),k),mixv((.185,-.035,1.135),(.15,-.02,1.14),k),62,mixv(tip,LIP['shosho'],.4),2.2,t)
    else: u=t-4.3; k=ease(u/6.4); play(RUN['open'],u*.92); upd(); tip=tipw(); shoot(mixv((2.05,1.02,1.02),(1.60,1.16,1.2),k),mixv((.27,-.02,.93),(.2,-.03,1.0),k),44,mixv(tip,LIP['shosho'],.3),2.8,t)
    dust_at(t); steam_at(t); track('tip',tipw(),int(round(t*FPS))); track('elbow',Z.fo.matrix_world.translation,int(round(t*FPS)))

# ---- people: the same movement, held still, while the person changes. The gaps are measured in the simulator.
def b_people():
    room(); furniture(); arm(); person('shosho'); person('baraka'); dust(); scan([Z.shosho]); scan([Z.baraka],flip=True); Z.r1=ring('FFB52E',2.6); c=mat('cushion',COL['mustard'],.85); bump(c,60,.3,1,.002); Z.cu=box('cushion',(.4,.39,1),(.02,0,.545),c,None,.03); Z.cu.modifiers['b'].segments=5; upd(); steam(Z.cup,(0,0,.08),.03,.16,1.2); steam(None,spout(),.03,.2,1.0)
def f_people(t):
    a,b,c,d=(say('people',i,'a') for i in(1,2,3,4)); play(RUN['open'],7.5); lean=8*ease((t-a+.1)/.7)*(1-ease((t-b+.35)/.6)); seat=.08*ease((t-b+.05)/.7)*(1-ease((t-c+.3)/.5)); boy=t>c+.3; person('shosho',seat,lean); person('baraka'); ln=1.52-1.25*ease(ramp(t,c-.12,c+.72)); cut([Z.shosho],ln if t>c-.12 else 9); cut([Z.baraka],ln); hide([Z.shosho],t>c+.72); hide([Z.baraka],t<c-.12); Z.cu.scale.z=max(.0005,seat); Z.cu.location.z=.545+seat/2; Z.cu.hide_render=seat<.002; upd()
    L=place(LIP['baraka']) if boy else place(LIP['shosho'],seat,lean); Z.r1.location=L; tip=tipw(); k=ease(t/12); z=ease((t-d)/2.4); e=mixv(mixv((1.28,1.18,1.2),(1.42,.62,1.2),k),(.66,1.24,1.11),z); g=mixv((.14,0,1.08),(.15,-.01,1.05),k); b_=ease((t-b+.5)/.8)*(1-ease((t-c+.2)/.7)); e=e+Vector((.62,.50,.05))*b_; g=g+Vector((0,.02,-.055))*b_; shoot(e,g,46,mixv(tip,L,.5),4,t); dust_at(t+11); steam_at(t+11); f=int(round(t*FPS)); track('tip',tip,f); track('lip',L,f)

# ---- learn: all 2,320 tries of the recorded run, in the order they happened
def b_learn():
    room(); furniture(); arm(); ghost(); Z.r1=ring('FFB52E',3); dust(130); night(1); J=D('paths.json'); X=np.fromfile(os.path.join(ROOT,'film','data','paths.f32'),'<f4').reshape(-1,J['points'],3).astype(float); K=np.array(J['kinds']); n,p=X.shape[:2]; Z.win=J['win']; Z.kinds=K; q0=np.concatenate([2*X[:,:1]-X[:,1:2],X,2*X[:,-1:]-X[:,-2:-1]],1); H=PART.get('smooth',3) if PART else 2; a_,b_,c_,d_=q0[:,:-3],q0[:,1:-2],q0[:,2:-1],q0[:,3:]; Y=np.stack([.5*(2*b_+(c_-a_)*u+(2*a_-5*b_+4*c_-d_)*u*u+(3*b_-a_-3*c_+d_)*u**3) for u in np.arange(H)/H],2).reshape(n,-1,3); X=np.concatenate([Y,X[:,-1:]],1); p=X.shape[1]
    d=np.gradient(X,axis=1); d/=np.linalg.norm(d,axis=2,keepdims=True)+1e-9; u=np.cross(d,[0,0,1.]); u/=np.linalg.norm(u,axis=2,keepdims=True)+1e-9; w=np.cross(d,u); s=3; ang=np.arange(s)*2*math.pi/s
    def tubes(idx,r,name,m):
        q=len(idx); V=(X[idx][:,:,None]+r*(np.cos(ang)[None,None,:,None]*u[idx][:,:,None]+np.sin(ang)[None,None,:,None]*w[idx][:,:,None])).reshape(-1,3); i=np.arange(q)[:,None,None]*p*s; j=np.arange(p-1)[None,:,None]*s; c=np.arange(s)[None,None,:]; F=np.stack([i+j+c,i+j+(c+1)%s,i+j+s+(c+1)%s,i+j+s+c],-1).reshape(-1,4); me=bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set('co',V.ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index',F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set('loop_start',np.arange(len(F))*4); me.update(); 
        for nm,v in(('birth',np.repeat(idx,p*s)),('u',np.tile(np.repeat(np.linspace(0,1,p),s),q)),('kind',np.repeat(K[idx],p*s))): me.attributes.new(nm,'FLOAT','POINT').data.foreach_set('value',v.astype('f'))
        o=obj(name,me,None,(0,0,0),m,False); o.visible_shadow=False; return o
    m=bpy.data.materials.new('paths'); m.use_nodes=True; m.surface_render_method='BLENDED'; N,L=nodes(m); N.remove(N['Principled BSDF']); at_=lambda k:(lambda q:(setattr(q,'attribute_name',k),q.outputs['Fac'])[1])(N.new('ShaderNodeAttribute'))
    def op(k,x,y=None,z=None,clamp=False):
        q=N.new('ShaderNodeMath'); q.operation=k; q.use_clamp=clamp
        for i,v in enumerate((x,y,z)):
            if v is None: continue
            if isinstance(v,(int,float)): q.inputs[i].default_value=v
            else: L.new(v,q.inputs[i])
        return q.outputs[0]
    val=lambda nm,v:(lambda q:(setattr(q,'name',nm),setattr(q.outputs[0],'default_value',v),q.outputs[0])[2])(N.new('ShaderNodeValue'))
    now,grow,keep,gain=val('now',0),val('grow',30),val('keep',500),val('gain',1); k0,k1,k2=val('g0',1),val('g1',1),val('g2',1); age=op('SUBTRACT',now,at_('birth')); U=at_('u'); front=op('DIVIDE',age,grow); vis=op('LESS_THAN',U,front); born=op('GREATER_THAN',age,0.0); head=op('MULTIPLY',op('SUBTRACT',1.0,op('MULTIPLY',op('SUBTRACT',front,U),5.0),None,True),op('LESS_THAN',front,1.25)); fade=op('SUBTRACT',1.0,op('DIVIDE',age,keep),None,True); fade=op('POWER',fade,1.5); K_=at_('kind'); g=op('ADD',op('MULTIPLY',k0,op('LESS_THAN',K_,.5)),op('ADD',op('MULTIPLY',k1,op('COMPARE',K_,1.0,.2)),op('MULTIPLY',k2,op('GREATER_THAN',K_,1.5))))
    st=op('MULTIPLY',op('MULTIPLY',op('MULTIPLY',vis,born),op('ADD',fade,op('MULTIPLY',head,3.0))),op('MULTIPLY',g,gain)); r=N.new('ShaderNodeValToRGB'); r.color_ramp.interpolation='CONSTANT'; e=r.color_ramp.elements; e[0].color=lin('FF2A12'); e[1].position=.25; e[1].color=lin('FFA410'); e.new(.75).color=lin('1EF07C'); L.new(op('DIVIDE',K_,2.0),r.inputs[0]); em=N.new('ShaderNodeEmission'); L.new(r.outputs[0],em.inputs[0]); hot=val('hot',1.25); L.new(op('MULTIPLY',hot,op('ADD',1.0,op('MULTIPLY',head,.8))),em.inputs[1]); t=N.new('ShaderNodeBsdfTransparent'); a=N.new('ShaderNodeMixShader'); L.new(op('MULTIPLY',.62,op('MULTIPLY',st,1.0,None,True)),a.inputs[0]); L.new(t.outputs[0],a.inputs[1]); L.new(em.outputs[0],a.inputs[2]); L.new(a.outputs[0],N['Material Output'].inputs[0]); Z.pn=N
    tubes(np.array([i for i in range(n) if i!=Z.win]),.00085,'paths',m); m2=m.copy(); m2.name='winner'; N2=m2.node_tree.nodes; q=next(x for x in N2 if x.type=='EMISSION'); m2.node_tree.links.remove(q.inputs[0].links[0]); q.inputs[0].default_value=lin('FFC04A'); Z.wn=N2; tubes(np.array([Z.win]),.0019,'winner',m2); Z.wpath=X[Z.win]
LEARN=[(0,0),(1.6,3),(3.2,40),(5.0,420),(6.9,980),(9.5,1700),(11.6,2306),(12.0,2320)]
def tries(t): return float(np.interp(t,*zip(*LEARN)))
def f_learn(t):
    n=tries(t); N=Z.pn; a=[say('learn',i,'a') for i in range(5)]; f=lambda i,j:ease((t-a[i]+.15)/.35)*(1-ease((t-a[j]+.1)/.35)); red,yel,gre=f(1,2),f(2,3),f(3,4); some=max(red,yel,gre); S_=lambda k,v:setattr(N[k].outputs[0],'default_value',v)
    S_('now',n); S_('grow',max(2.2,14+n*.03) if n>4 else 2.2); S_('keep',2600 if t<11.2 else 2600-(ease((t-11.2)/1.9)*2590)); S_('gain',.50*(1-.35*ramp(n,250,1500))*(1-ease((t-11.6)/1.6))); S_('g0',1+2.0*red-.86*max(yel,gre)-.5*ease((t-a[4])/.6)); S_('g1',1.6+5.5*yel-1.3*max(red,gre)); S_('g2',.85-.68*max(red,yel)+.55*gre+.5*ease((t-a[4])/.6))
    Z.wn['now'].outputs[0].default_value=Z.win+1e3*ramp(t,11.7,12.6) if t>11.7 else -1; Z.wn['grow'].outputs[0].default_value=900; Z.wn['keep'].outputs[0].default_value=1e9; Z.wn['gain'].outputs[0].default_value=1.7; Z.wn['hot'].outputs[0].default_value=3.2
    # the arm replays tries from the run: the first in real time, then faster and faster
    R=RUN['reps']; T=R[0]['q']; cyc=[(.6,3.55,0),(3.6,5.4,1),(5.4,6.8,2),(6.8,8.0,3),(8.0,9.2,4),(9.2,10.4,4),(12.2,99,5)]; hit=[(x,y,i) for x,y,i in cyc if x<=t<y]
    if hit: x,y,i=hit[0]; r=R[i]; L=len(r['q'])/4/60; pose(at(r['q'],min((t-x)*(L/(y-x) if i<5 else 1.9),L),4,60),at(r['sl'],min((t-x)*(L/(y-x) if i<5 else 1.9),L),2,60))
    else: pose(at(R[0]['q'],0,4,60))
    k=t/14.4; th=math.radians(72-128*ease(k*.92+.04)); rad=2.0-.42*ease(k*1.1); upd(); shoot((.28+rad*math.cos(th),-.12+rad*math.sin(th),1.34+.22*math.sin(k*3.0)),(.24,-.1,.99),38,(.25,-.1,1.0),5.6,t); dust_at(t+23); Z.r1.scale=(1+.15*math.sin(t*4),)*3; dim(Z.gm,.55+.8*yel); track('lip',LIP['shosho'],int(round(t*FPS)))

# ---- test: 14 loose beads, one real recorded run, close up
def b_test():
    room(); furniture(); arm(); dust(200); night(.0); Z.straw.hide_render=True; Z.tea.hide_render=True; Z.kettle.hide_render=True; ghost('4FA8FF'); dim(Z.gm,.35)
    for o in Z.cup.children:
        if o.name.startswith('cup'): g=mat('glass','FFFFFF',.03); g.node_tree.nodes.clear(); N,L=nodes(g); lw=N.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.28; gl=N.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value=.04; tr=N.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value=(.96,.985,.985,1); mx=N.new('ShaderNodeMixShader'); ou=N.new('ShaderNodeOutputMaterial'); hf=N.new('ShaderNodeMath'); hf.operation='MULTIPLY'; hf.inputs[1].default_value=.38; L.new(lw.outputs['Fresnel'],hf.inputs[0]); L.new(hf.outputs[0],mx.inputs[0]); L.new(tr.outputs[0],mx.inputs[1]); L.new(gl.outputs[0],mx.inputs[2]); L.new(mx.outputs[0],ou.inputs[0]); g.surface_render_method='BLENDED'; o.data.materials.clear(); o.data.materials.append(g); o.visible_shadow=False
    Z.B=np.array(RUN['exam']['b']).reshape(-1,14,3); Z.Q=np.array(RUN['exam']['q']).reshape(-1,4)
TESTGO=3.35
def f_test(t):
    i=min(max((t-TESTGO)*60,0),len(Z.B)-1.001); a=int(i); w=i-a; pose(Z.Q[a]*(1-w)+Z.Q[a+1]*w); B=Z.B[a]*(1-w)+Z.B[a+1]*w; upd(); fr=int(round(t*FPS))
    if a>0: v=Z.B[a+1]-Z.B[a]
    else: v=B*0
    for j,b in enumerate(Z.beads):
        b.location=B[j]; s=v[j]; L=float(np.linalg.norm(s)); 
        if L>1e-6: b.rotation_mode='QUATERNION'; b.rotation_quaternion=Quaternion(Vector((-s[1],s[0],1e-6)).normalized(),L/.0085*30/ FPS)@b.rotation_quaternion
        track(f'b{j}',B[j],fr)
    c=Z.cup.matrix_world.translation; k=ease(t/9.5); th=math.radians(52-34*k); q_=ease((t-3.2)/2.2); r=.235+.15*q_; el=.37-.02*q_; shoot((c.x+r*math.cos(th),c.y+r*math.sin(th),c.z+el),(c.x,c.y,c.z+.028),62-4*q_,Vector(B.mean(0))+Vector((.012,.012,0)),7,t,.35); dust_at(t+40); track('cup',c+Vector((0,0,.05)),fr)

# ---- sit: morning again, and only now does somebody take the chair
def b_sit(): room(); furniture(); arm(); person('shosho'); dust(); scan([Z.shosho],width=.05); ghost(); upd(); steam(Z.cup,(0,0,.08),.03,.16,1.2); steam(None,spout(),.03,.2,1.0)
def f_sit(t):
    play(RUN['open'],0); night(1-ease(t/1.9)); k=ease((t-.35)/1.75); cut([Z.shosho],.35+1.15*k if t>.35 else -9); dim(Z.gm,1.2*(1-ease((t-.7)/1.2))); upd(); j=t/2.95; shoot(mixv((2.35,1.5,1.12),(2.0,1.42,1.22),ease(j)),(.12,0,.9),40,(.1,0,1.0),3.2,t); dust_at(t+50); steam_at(t+50)

# ---- switch: the real app on a tablet, one big button, and the arm behind it
APP=next((d for d in(os.path.join(ROOT,'film','app'),os.path.join(ROOT,'film','out','app')) if os.path.isdir(d)),''); PR=TL['press']
def b_switch():
    room(); furniture(); arm(); person('shosho'); dust(); w=mottle(mat('table','7A4526',.3,0,.4),'5A3018','8F5228',7,(1,9,1)); bump(w,40,.2,3,.001,(1,12,1)); T=Z.tb=empty('table_e',None,(1.10,.93,.80)); T.rotation_euler.z=math.radians(40); box('table',(.46,.50,.028),(.03,0,-.014),w,T,.008); al=mat('alu','2A2E38',.35,.7); st=empty('tab',T,(-.05,.0,.004)); st.rotation_euler.y=math.radians(-17); box('foot',(.12,.12,.006),(-.092,0,.003),mat('foot','2A2E38',.35,.7),T,.002); box('leg',(.006,.10,.096),(-.117,0,.050),mat('leg','2A2E38',.35,.7),T,.002,(0,math.radians(24),0)); box('tablet',(.009,.285,.185),(0,0,.0925),al,st,.004); bz=mat('bezel','07090F',.08,0,1); box('bezel',(.002,.277,.177),(.0045,0,.0925),bz,st,.0009)
    m=bpy.data.materials.new('screen'); m.use_nodes=True; N,L=nodes(m); im=N.new('ShaderNodeTexImage'); Z.im=bpy.data.images.new('app',8,8); im.image=Z.im; Z.imn=im; b=N['Principled BSDF']; b.inputs['Base Color'].default_value=(0,0,0,1); b.inputs['Roughness'].default_value=.12; b.inputs['Emission Strength'].default_value=1.5; hs=N.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=1.22; gm=N.new('ShaderNodeGamma'); gm.inputs[1].default_value=1.28; L.new(im.outputs[0],hs.inputs['Color']); L.new(hs.outputs[0],gm.inputs[0]); L.new(gm.outputs[0],b.inputs['Emission Color']); me=grid([(.0062,-.1305,.0109),(.0062,.1305,.0109),(.0062,.1305,.1741),(.0062,-.1305,.1741)],[(0,1,2,3)]); u=me.uv_layers.new(); [setattr(u.data[k],'uv',v) for k,v in enumerate([(0,0),(1,0),(1,1),(0,1)])]; Z.scr=obj('screen',me,st,(0,0,0),m,False)
    B=empty('btn',T,(.135,.075,0)); lathe('btn_b',[(0,0),(.058,0),(.06,.004),(.056,.016),(.047,.019),(.046,.012),(0,.012)],mat('btnb',COL['cobalt'],.22,0,1),B); Z.dm=mat('btnd',COL['tomato'],.18,0,1,.0001); Z.btn=lathe('btn_d',[(0,.031),(.012,.0305),(.026,.0285),(.037,.0245),(.043,.018),(.0435,.010),(0,.010)][::-1],Z.dm,B); torus('btn_r',.0475,.002,mat('btr',COL['brass'],.2,.95),B,(0,0,.0185)); Z.bt=B; tube('wire',[(-.05,-.02,.006),(-.09,-.05,.004),(-.13,-.02,.004),(-.17,.0,.004)],.0022,mat('cable','14213D',.5),B)
    m,k=glowmat('pulse','FFD27A',0,.01,1); Z.pk=k; Z.pulse=torus('pulse',.062,.0016,m,B,(0,0,.004)); Z.pulse.visible_shadow=False; upd(); steam(Z.cup,(0,0,.08),.03,.16,1.2); steam(None,spout(),.03,.2,1.0)
def press(t): return max((1-abs((t-p)/.16)) if abs(t-p)<.16 else 0 for p in(PR['go'],PR['go']+PR['stop'],PR['go']+PR['resume']))
def f_switch(t):
    fr=int(round(t*FPS)); p=next((x for x in(os.path.join(APP,f'{fr:04d}.{e}') for e in('webp','png')) if os.path.exists(x)),None)
    if p: old=Z.imn.image; Z.imn.image=bpy.data.images.load(p); bpy.data.images.remove(old)
    play(RUN['stop'],max(0,t-PR['go'])); q=ease(press(t)*1.4); Z.btn.location.z=-.0075*q; Z.dm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.02+1.6*q; since=min([t-x for x in(PR['go'],PR['go']+PR['stop'],PR['go']+PR['resume']) if t>=x] or [9]); s=1+.75*out3(since/.45); Z.pulse.scale=(s,s,1); Z.pk.inputs[1].default_value=0; Z.pk.inputs[2].default_value=3.2*(1-min(1,since/.45))**1.5
    upd(); M=Z.tb.matrix_world; scr=M@Vector((-.02,0,.10)); btn=Z.bt.matrix_world.translation; a=ease(t/5.2); m=ease((t-PR['go']-.05)/1.25); A1=mixv(M@Vector((.78,.12,.37)),M@Vector((.69,.07,.33)),a); G1=mixv(M@Vector((.03,.02,.070)),M@Vector((.032,.02,.077)),a); A2=mixv((2.34,1.80,1.50),(2.20,1.70,1.46),ease((t-5.4)/5)); G2=Vector((.64,.44,.915)); foc=mixv(scr,mixv(tipw(),LIP['shosho'],.2),m); shoot(A1.lerp(A2,m),G1.lerp(G2,m),44-7*m,foc,4.5+1.1*m,t,.8); dust_at(t+60); steam_at(t+60)
    for i,(y,z) in enumerate(((-.1305,.0109),(.1305,.0109),(.1305,.1741),(-.1305,.1741))): track(f's{i}',Z.scr.matrix_world@Vector((.0062,y,z)),fr)
    track('btn',btn+Vector((0,0,.03)),fr); track('tip',tipw(),fr); track('wrist',Z.ha.matrix_world.translation,fr)

# ---- lips: in profile, against the window
def b_lips(): room(); furniture(); arm(); person('shosho'); dust(420); upd(); steam(Z.cup,(0,0,.08),.03,.18,1.8); steam(None,spout(),.03,.2,1.3); Z.key.data.energy=60
def f_lips(t):
    play(RUN['stop'],t+SH['lips']['start']-SH['switch']['start']-PR['go']); upd(); k=ease(t/5.4+.05); tip=tipw(); shoot(mixv((.66,1.62,1.13),(.50,1.42,1.15),k),mixv((.15,-.05,1.085),(.12,-.04,1.095),k),56,mixv(tip,LIP['shosho'],.6),2.4,t); dust_at(t+70); steam_at(t+70); track('tip',tip,int(round(t*FPS)))

# ---- made: a carousel. First the Blender designs, then the Meshy model wipes across each one
MODELS=['arm','chair','kettle','shosho','baraka']; FIT=dict(arm=(1.12,68),chair=(.68,38),kettle=(2.6,205),shosho=(.60,14),baraka=(.70,2)); R0=1.75
def design(name,parent):
    with bpy.data.libraries.load(os.path.join(ROOT,'blender','ref',name+'.blend')) as (f,t): t.objects=f.objects
    r=[]
    for o in t.objects:
        if o and o.type in('MESH','CURVE') and o.location.z>-10: C.objects.link(o); o.parent=parent; o.hide_render=False; r.append(o)
        elif o: bpy.data.objects.remove(o)
    return r
def b_made():
    f=mottle(mat('stagef','14285E',.28,0,.5),'0F1F4A','1A3373',1.5); obj('stagefloor',grid([(-9,-9,0),(9,-9,0),(9,9,0),(-9,9,0)],[(0,1,2,3)]),None,(0,0,0),f,False); cy=mat('cyc','1C3478',.95); lathe('cyc',[(7,-.1),(7,5)],cy,None,(0,0,0),96); Z.car=empty('car'); Z.items={}; cr=mat('ped',COL['cream'],.3,0,.7); cb=mat('pedr',COL['cobalt'],.25,0,.8); br=mat('pedb',COL['brass'],.22,.95); lathe('disc',[(0,.03),(2.35,.03),(2.4,.02),(2.4,0)],mat('disc','10204C',.18,.2,.8),Z.car,(0,0,0),160); torus('discr',2.4,.012,br,Z.car,(0,0,.022),None,160)
    for i,n in enumerate(MODELS):
        th=math.radians(90+72*i); p=empty('ped_'+n,Z.car,(R0*math.cos(th),R0*math.sin(th),0)); p.rotation_euler.z=th; lathe('pd',[(0,.16),(.36,.16),(.372,.152),(.372,.05),(.39,.04),(.39,.03)],cr,p,(0,0,0),96); torus('pr',.373,.009,cb,p,(0,0,.13),None,96); turn=empty('turn_'+n,p,(0,0,.16)); k,yaw=FIT[n]; h=empty('h_'+n,turn); h.scale=(k,)*3; g=[]
        ml=model(n); model_parts=list(ml)
        for nm,q in ml.items(): q.parent=h; q.location=(0,0,{'upper':.05,'fore':.35,'hand':.63}.get(nm,0)); g.append(q)
        d=design(n,h); upd(); dg=bpy.context.evaluated_depsgraph_get()
        for q in d: me=bpy.data.meshes.new_from_object(q.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg); q2=bpy.data.objects.new(n+'_d',me); C.objects.link(q2); q2.parent=h; q2.matrix_local=q.matrix_local.copy(); q2['src']=q.name
        if n=='arm':
            upd() # a new object's matrix reads wrong until the scene has been updated
            from mathutils import Matrix as M_
            J=lambda z,a:M_.Translation((0,0,z))@M_.Rotation(math.radians(a),4,'Y')@M_.Translation((0,0,-z)); up_=J(.05,-24); fo_=up_@J(.35,88); ha_=fo_@J(.62,-64); W=dict(base=M_(),upper=up_,fore=fo_,hand=ha_)
            for nm,q in zip(model_parts,g): q.matrix_local=W.get(nm,M_())@q.matrix_local
            for q in h.children:
                if q in g or q in d: continue
                P=[q.matrix_local@v.co for v in q.data.vertices]; c=sum(P,Vector())/len(P); q.matrix_local=W['hand' if c.z>.608 or (c.x>.045 and c.z>.5) else 'fore' if c.z>.334 else 'upper' if c.z>.0225 else 'base']@q.matrix_local
            upd()
        names={q.name for q in d}; [bpy.data.objects.remove(q) for q in d]; d=[q for q in h.children if q.get('src') in names]; upd(); 
        for q in d:
            for ps in q.data.materials: ps and setattr(ps,'use_backface_culling',False)
        P=[h.matrix_world.inverted()@q.matrix_world@Vector(v) for q in g for v in q.bound_box]; lo=[min(v[j] for v in P) for j in range(3)]; hi=[max(v[j] for v in P) for j in range(3)]; h.location=(-k*(lo[0]+hi[0])/2,-k*(lo[1]+hi[1])/2,-k*lo[2]); scan(g,'X',True,'FFE2A0',.02,0); scan([q for q in d if q.type in('MESH','CURVE')],'X',False,'FFE2A0',.02,0,True); Z.items[n]=(turn,g,d,yaw)
    m,k=glowmat('bar','FFE7B0',0,.01,1); Z.bark=k; Z.bar=box('bar',(.0035,.0035,1.0),(0,R0+.40,.68),m,None,0); Z.bar.visible_shadow=False
    light('AREA','k',(2.2,4.6,2.7),(0,R0,.45),190,'FFE4BD',1.3); light('AREA','f',(-2.6,4.2,1.5),(0,R0,.5),60,'BFD4FF',1.6); light('SPOT','rim',(-1.1,.0,2.6),(0,R0,.5),260,'9FC2FF',.15,1.0); light('SPOT','rim2',(1.5,.2,2.2),(0,R0,.5),200,'FFC98A',.15,1.0); light('SPOT','bgs',(0,1,3.6),(0,-6.8,1.2),900,'6C93FF',.5,1.9); Z.bg=world(.22)
STEP=SH['made'].get('steps') or [.45,1.25,2.0,2.8,3.6]; WIPE=SH['made'].get('wipes') or [4.9,5.9,6.8,7.7,8.6]
def f_made(t):
    idx=0
    for i,x in enumerate(STEP[1:],1): idx=i-1+ease((t-x+.3)/.5) if t>x-.3 else idx
    for i,x in enumerate(WIPE): idx=4+i+ease((t-x+.42)/.5) if t>x-.42 else idx
    Z.car.rotation_euler.z=-math.radians(72*idx); 
    for i,n in enumerate(MODELS):
        turn,g,d,yaw=Z.items[n]; k=out3((t-WIPE[i]-.02)/.75) if t>WIPE[i]-.02 else 0; x=.62-1.24*k; own=0 if abs(((idx-i+2.5)%5)-2.5)<.5 else None; away=ease((t-STEP[i]-.75)/(WIPE[i]-STEP[i]-1.35)); turn.rotation_euler.z=math.radians(yaw)+(.45*(t-STEP[i]-.4))*(1-away)+(2*math.pi+.45*(t-WIPE[i]-.5))*away
        done=t>WIPE[i]+.8; cut(g,-9 if done else (x if k>0 else 9)); cut(d,-9 if done else (x if k>0 else -9))
        for o in g: o.hide_render=k<=0
        for o in d: o.hide_render=done
    # design shows where x < cut ; Meshy where x > cut (the picture's left is +x)
    for i,n in enumerate(MODELS):
        turn,g,d,yaw=Z.items[n]; k=out3((t-WIPE[i]-.02)/.75) if t>WIPE[i]-.02 else 0; cut(d,.62-1.24*k if 0<k<1 else (9 if k<=0 else -9))
    kk=[(t-w-.02)/.75 for w in WIPE if 0<=t-w-.02<.75]; Z.bark.inputs[1].default_value=0; Z.bark.inputs[2].default_value=6*math.sin(math.pi*min(1,kk[0]*1.02)) if kk else 0; Z.bar.location.x=.62-1.24*out3(kk[0]) if kk else 9
    upd(); shoot((.0,R0+2.3,.98+.05*math.sin(t*.5)),(0,R0,.56),48,(0,R0+.12,.5),2.8,t,.5); fr=int(round(t*FPS)); i=int(round(idx))%5; k=(t-WIPE[i]-.02)/.75; track('line',(.62-1.24*out3(k) if k>0 else .62,R0,.5),fr); track('top',(0,R0,.95),fr)

# ---- end: a drawing of the arm (it has not been built), then the arm on its tray and the name
def b_end():
    room(); furniture(False); arm(); dust(); bpy.ops.object.select_all(action='DESELECT'); m,k=glowmat('holo','7FC4FF',2.4,2.0,.03); Z.hk=k; Z.holo=[]
    for e,o in((Z.base,'base'),(Z.up,'upper'),(Z.fo,'fore'),(Z.ha,'hand')): q=Z.arm[o].copy(); q.data=Z.arm[o].data.copy(); q.data.materials.clear(); q.data.materials.append(m); [setattr(f,'material_index',0) for f in q.data.polygons]; C.objects.link(q); q.parent=e; q.visible_shadow=False; vn=np.empty(len(q.data.vertices)*3,'f'); vc=vn.copy(); q.data.vertices.foreach_get('co',vc); q.data.vertices.foreach_get('normal',vn); q.data.vertices.foreach_set('co',vc+.0009*vn); q.data.update(); Z.holo.append(q)
    Z.solid=[o for o in Z.arm.values()]; scan(Z.solid,width=.03); scan(Z.holo,flip=True,width=.004); Z.extra=[o for o in Z.cup.children]; upd(); steam(Z.cup,(0,0,.08),.03,.16,1.2); steam(None,spout(),.03,.2,1.0); Z.st=[o for o in bpy.data.objects if o.name.startswith('steam')]
def f_end(t):
    a=say('end',1,'a'); T=say('end',2,'a'); k=ease((t-a+.2)/1.5); play(RUN['open'],0 if t<T-.2 else 0); q0=np.array([1.0744+.35,.0,.55,-.55]); q1=at(RUN['open']['q'],0,4,30); s=ease((t-a-.75)/1.5); pose(q0*(1-s)+q1*s); night(1-k); kc=ease((t-a+.15)/1.15); cut(Z.solid,.70+.85*kc); cut(Z.holo,.70+.85*kc); hide(Z.solid,kc<=0); hide(Z.holo,kc>=1); dim((None,Z.hk),2.6); 
    for o in Z.extra+Z.st: o.hide_render=k<.75
    Z.kettle.hide_render=False; upd(); u=ease(t/5.6); v=ease((t-a+.1)/2.6); th=math.radians(62-26*u); e1=Vector((.40+1.75*math.cos(th),-.24+1.75*math.sin(th),1.16)); g1=Vector((.40,-.02,1.10)); e2=mixv((1.95,1.0,1.12),(1.86,1.06,1.13),ease((t-6)/6)); g2=Vector((.42,.33,.93)); shoot(e1.lerp(e2,v),g1.lerp(g2,v),46-4*v,Vector((.36,-.26,1.05)).lerp(Vector((.45,-.02,.85)),v),4,t); dust_at(t+80); steam_at(t+80); fr=int(round(t*FPS))
    for nm,e in(('sh',Z.up),('el',Z.fo),('wr',Z.ha),('cup',Z.cup)): track(nm,e.matrix_world.translation,fr)
# ---- thumb: the picture on the video's cover. She is on the right, the words go on the left
def f_thumb(t):
    play(RUN['open'],4.07); upd(); tip=tipw(); v=[((1.02,.66,1.17),(.175,-.165,1.125),50),((.98,.42,1.13),(.12,-.20,1.115),46),((1.25,.95,1.22),(.17,-.20,1.09),50)][min(2,int(t*FPS+.5))]; shoot(v[0],v[1],v[2],mixv(tip,LIP['shosho'],.45),3.2,0,0); dust_at(3); steam_at(3.4)
SHOTS=dict(thumb=(b_open,f_thumb),open=(b_open,f_open),people=(b_people,f_people),learn=(b_learn,f_learn),test=(b_test,f_test),sit=(b_sit,f_sit),switch=(b_switch,f_switch),lips=(b_lips,f_lips),made=(b_made,f_made),end=(b_end,f_end))
