"""Install the four full engines on the airframe. Use a second set of object
placements for the running exhibit so all shared still cameras stay frozen.
"""
import bpy
from math import *
from mathutils import Matrix
from studio import collection
from trent_display import SPEED,SHORT,CTL,LENGTH,pivot

def install(sc):
    master,s=sc[1],sc[42]
    axes={}
    for j in range(1,5):
        axes[j]=next(o for o in master.objects if o.name.startswith(f'E{j}  06  ')).matrix_world.copy()
    # Master shows the entire refined assembly at the static inspection pose.
    replace=[c for c in master.collection.children if c.name in ('Engines','Engine accessories')]
    assert len(replace)==2
    for c in replace:
        master.collection.children.unlink(c)
    folders=[c for c in s.collection.children if c.name.startswith('42   Trent 970 • Engine')]
    assert len(folders)==4
    for c in folders:
        master.collection.children.link(c)
        s.collection.children.unlink(c)
        c.name=c.name.replace('42   ','Detailed • ')
    pylons=s.collection.children['42   Pylons']
    master.collection.children.link(pylons)
    pylons.name='Detailed • Pylons'
    for k in (1,42):
        sc[k]['Propulsion']='Four complete three-shaft display engines, one set of shared component meshes'
    holder=sc[37].objects[CTL]
    controls=next(c for c in sc[37].collection.children if holder.name in c.objects)
    s.collection.children.link(controls)
    layer=s.view_layers[0]
    layer.objects.active=holder
    holder.select_set(True,view_layer=layer)
    for c in folders:
        j=int(c.name[-1])
        new=collection('42   Engine '+str(j),s.collection)
        new.color_tag='COLOR_02'
        reference=bpy.data.objects.new(f'E{j} • Local engine axis',None)
        reference.empty_display_type='ARROWS'
        reference.empty_display_size=.22
        reference.matrix_world=axes[j]
        reference['Installation']=j
        new.objects.link(reference)
        drivers={}
        for q in SPEED:
            rotor=pivot(new,holder,42,q,0)
            rotor.name=f'E{j} • '+SHORT[q]+' rotor'
            rotor.parent=reference
            drivers[SHORT[q]]=rotor
        for o in c.objects:
            if o.get('Spool') in drivers:
                part=o.copy()
                part.name='Running '+o.name
                new.objects.link(part)
                part.parent=drivers[o['Spool']]
                part.matrix_basis=axes[j].inverted_safe()@o.matrix_world
            else:new.objects.link(o)
    markers=sorted(s.timeline_markers,key=lambda m:m.frame)
    s.animation_data_clear()
    for i,m in reversed(list(enumerate(markers))):
        m.frame=i*LENGTH+1
        s.view_settings.exposure=m.camera['exposure']
        s.keyframe_insert(data_path='view_settings.exposure',frame=m.frame)
    s.frame_end=len(markers)*LENGTH
    s.render.fps=24
    s.frame_set(1)
    for k in (1,42):
        obs=[o for o in sc[k].objects if o.type=='MESH']
        shipped=[o for o in obs if o.get('Engine')]
        assert {o['Engine'] for o in shipped}=={1,2,3,4}
        assert sum(o['Layer']=='Blades' for o in shipped)==4*42
        assert sum(o['Layer']=='Fan' and o.get('Count per ring')==24 for o in shipped)==4
        print('Four detailed engines',k,len(obs),len(shipped),sum(len(o.data.loop_triangles) for o in obs),flush=True)
