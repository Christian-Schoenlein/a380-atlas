"""Midday exterior, with an alternate neutral floor for engineering views."""
from studio import *
from random import Random

def environment(s):
    col=collection('Studio • Sun & sky')
    world=bpy.data.worlds.new('Studio • High cloud');s.world=world;world.use_nodes=True
    nt=world.node_tree;bg=nt.nodes.get('Background')
    env=nt.nodes.new("ShaderNodeTexEnvironment")
    env.image=bpy.data.images.load(str(ASSET/'afternoon.hdr'),check_existing=True)
    env.location=(-345,200)
    tx=nt.nodes.new("ShaderNodeTexCoord");tx.location=(-960,200)
    mp=nt.nodes.new("ShaderNodeMapping");mp.location=(-665,200)
    mp.inputs['Rotation'].default_value[2]=radians(97)
    nt.links.new(tx.outputs['Generated'],mp.inputs[0]);nt.links.new(mp.outputs[0],env.inputs[0])
    nt.links.new(env.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=1.052
    sun=bpy.data.lights.new('High sun','SUN')
    sun.energy=3.54;sun.angle=.031;sun.color=(1.,.91,.775)
    ob=bpy.data.objects.new('High sun',sun);col.objects.link(ob)
    ob.rotation_euler=Vector((.56,.642,-.96)).to_track_quat('-Z','Y').to_euler()
    area('Sky bounce',(11,-32,23),(26,1,7),58,5170,col,(.83,.93,1),12)
    area('Warm rim',(39,41,21),(32,0,4),55,18700,col,(1.,.945,.851),9)
    return col

def concrete():
    m=mat('Stage • concrete','908e8a',.67,.077)
    nt=m.node_tree;bs=nt.nodes.get("Principled BSDF")
    def add(key,x,y):
        a=nt.nodes.new("ShaderNode"+key);a.location=(x,y);return a
    link=nt.links.new
    tc=add('TexCoord',-1410,150)
    def noise(k,y,detail=4):
        n=add('TexNoise',-1150,y)
        n.inputs['Scale'].default_value=k;n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.64;link(tc.outputs['Object'],n.inputs['Vector']);return n
    def blend(a,b,weight,x,y,mode="MIX"):
        n=add("MixRGB",x,y);n.blend_type=mode;n.inputs[0].default_value=weight
        link(a,n.inputs[1]);link(b,n.inputs[2]);return n.outputs[0]
    n1=noise(.148,710);n2=noise(2.77,370);n3=noise(101,-40,2.1)
    g=blend(blend(n1.outputs[0],n2.outputs[0],.415,-855,588),n3.outputs[0],.425,-603,513)
    ramp=add('ValToRGB',-386,512)
    for i,c in enumerate(('626265','a3a099')):
        t=ramp.color_ramp.elements[i];t.position=(.287,.742)[i];t.color=(*srgb(c),1)
    link(g,ramp.inputs[0])
    attrs=add("Attribute",-382,830);attrs.attribute_name='Batch'
    tx=add('TexImage',-553,-422)
    tx.image=bpy.data.images.load(str(ASSET/'stand.jpg'),check_existing=True)
    tx.image.colorspace_settings.name='Non-Color';tx.extension='EXTEND'
    pos=add('Mapping',-876,-390);pos.inputs['Scale'].default_value=(1/139,1/139,1)
    pos.inputs['Location'].default_value=(.5-33/139,.5,0)
    link(tc.outputs['Object'],pos.inputs[0]);link(pos.outputs[0],tx.inputs[0])
    tone=blend(ramp.outputs[0],attrs.outputs['Color'],.73,-100,640,'MULTIPLY')
    link(blend(tone,tx.outputs[0],.93,110,384,'MULTIPLY'),bs.inputs['Base Color'])
    bump=add("Bump",-195,-129)
    bump.inputs['Distance'].default_value=.0036;bump.inputs['Strength'].default_value=.4
    link(n3.outputs[0],bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
    return m

def apron():
    col=collection('Studio • Apron')
    filler=mat('Stage • Expansion joints','393b40',.81)
    wash=mat('Stage • Remote apron','7f7f7d',.73,.03,noise=(.28,.19,.012,.16))
    cement=concrete()
    b=Batch()
    grid=6.125
    b.box((33,0,-.157),(4800,4800,.25),wash)
    b.box((33,0,-.052),(54*grid,48*grid,.088),filler)
    b.finish('Apron base and expansion joint bed',col)
    b=Batch()
    for i in range(-27,27):
        for j in range(-24,24):
            x=33+(i+.5)*grid;y=(j+.494)*grid-.579
            b.box((x,y,-.031),(grid-.017,grid-.017,.061),cement)
    ob=b.finish('Cast slab grid',col)
    data=ob.data.attributes.new('Batch','FLOAT_COLOR','POINT')
    rng=Random(226)
    colors=[(v,v,v*.994,1) for v in [rng.uniform(.917,1.029) for _ in range(54*48)]]
    ar=np.repeat(np.asarray(colors,np.float32),len(ob.data.vertices)//len(colors),axis=0)
    data.data.foreach_set('color',ar.ravel())
    yellow=mat('Stand • Taxiing yellow','e3ad27',.585,.03,noise=(116,.22,.002,.457))
    black=mat('Stand • Rubber black','343638',.612,.024,noise=(172,.31,.003,.6))
    white=mat('Stand • Chalk','c5c6bf',.654,.045,noise=(151,.198,.0024,.38))
    red=mat('Stand • Red safety paint','b74837',.631,.065,noise=(101,.218,.0018,.374))
    b=Batch()
    def line(x,y,l,w,m,h=.001):
        b.box((x,y,h),(l,w,.0018),m)
    line(46.875,0,84.19,.28,black);line(46.875,0,84.04,.156,yellow,.003)
    for x,w in [(4.97,4.0),(12.272,3.2),(15.27,3.2),(19.806,3.)]:
        line(x,0,.327,w,black,.0031);line(x,0,.166,w-.122,yellow,.005)
    for s in (-1,1):
        for i in range(29):
            line(-7.35+i*3.48,s*44.85,1.76,.152,white)
        line(32,s*45.22,82,.152,red)
        for k in range(13):
            line(-8.74,s*(1.9+k*3.45),.18,1.71,white)
        for j,x0 in enumerate([20.83,28.28]):
            y0=s*[14.676,25.434][j]
            for f in (-1,1):line(x0+3.711,y0+f*3.424,7.595,.121,white)
            line(x0,y0,.164,6.998,white)
            for i in range(6):
                line(x0-.249,y0+i*1.215-3.046,.196,.756,red)
    b.finish('Arrival centreline and service markings',col)
    b=Batch()
    # Remote taxiway and service lanes give low cameras a scaled horizon.
    for sign in (-1,1):
        for lane in [76.3,124.4]:
            b.box((33,lane*sign,.005),(356,.102,.008),yellow)
        for k in range(-23,25):
            b.box((33+k*6.37,sign*88.9,.005),(3.262,.198,.01),white)
        b.box((33,sign*86.12,.005),(352,.134,.009),white)
        b.box((33,sign*91.68,.005),(352,.134,.009),white)
        b.box((33+sign*116,0,.005),(.121,284,.008),yellow)
    b.finish('Remote taxiways • striping',col)
    import horizon
    horizon.build(col)
    return col

def neutral():
    col=collection('Studio • Gallery floor')
    floor=mat('Stage • Clear resin','afb9c4',.481,.18,noise=(.23,.11,.004,.046))
    mesh('Floor • cool grey',[(-900,-900,-.003),(900,-900,-.003),(900,900,-.003),(-900,900,-.003)],[(0,1,2,3)],col,floor,False)
    col.hide_render=True;col.hide_viewport=True
    return col

def build(s):
    environment(s);apron();neutral()

