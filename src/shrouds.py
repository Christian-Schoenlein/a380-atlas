"""Close the detailed Trent housing at the true bearing face.

The lighter companion engines use a shorter set of LP stages and a
different bypass lip. Preserve their original materials, render meshes
and rig. Only the detailed four-engine installations use these profiles.
"""
import numpy as np
import bpy
import machinery

complete={}
fitted={}
def reset():
    complete.clear()
    fitted.clear()
    for gen in (machinery.exhaust,machinery.nacelle):
        for name,g in gen(refit=True):
            if name.startswith(('03  ','09  Core','10  ')):
                complete[name]=g.mesh('Fitted • '+name)
    assert len(complete)==3

def smooth(a,b,u):
    x=np.clip((u-a)/(b-a),0,1)
    return x*x*(3-2*x)

def fit(o,axis):
    if o in fitted:return fitted[o]
    name=o.name[4:]
    if name in complete:
        mesh=complete[name]
    elif name.startswith(('Wing junction','Fasteners, hinges')):
        mesh=o.data.copy()
        mesh.name='Detailed • '+o.data.name
        # The inboard pylon blankets rotate onto the top of the hot
        # nozzle. Leave the leading edge and upper wing attachment alone.
        back=o.matrix_world.inverted_safe()@axis
        to_engine=np.asarray(back.inverted_safe(),dtype='f')
        pts=np.empty((len(mesh.vertices),3),dtype='f')
        mesh.vertices.foreach_get('co',pts.ravel())
        local=pts@to_engine[:3,:3].T+to_engine[:3,3]
        x,y,z=local.T
        curve=smooth(4.29,5.49,x)*(1-smooth(6.47,7.56,x))*(1-smooth(1.11,2.01,z))
        metres=.192 if o.name[1] in '14' else .248
        pts+=np.asarray(back,dtype='f')[:3,2]*(curve*metres)[:,None]
        mesh.vertices.foreach_set('co',pts.ravel())
        mesh.update()
    else:return o
    q=bpy.data.objects.new(o.name[:4]+'• '+name,mesh)
    q.matrix_world=o.matrix_world.copy()
    q['Refit']=o.name
    fitted[o]=q
    return q
