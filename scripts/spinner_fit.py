"""Broad-phase radius and full BVH checks against the installed skins and systems.

Only the original envelope around each engine is considered here. The rotating
assemblies versus each other and their own cases are covered by rotor_check.
"""
from pathlib import Path
import bpy,math,sys,os
from mathutils import Matrix
from mathutils.bvhtree import BVHTree
import numpy as np
from collections import Counter
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
from section_check import xyz
from trent_display import SPEED,SHORT

def check(s,samples=3,strict=False,indices=(1,2,3,4)):
    bpy.context.window.scene=s
    s.frame_set(1)
    bpy.context.view_layer.update()
    total=0;all_hits=Counter()
    for j in indices:
        mounts=[o for o in s.objects if o.type=='MESH' and o.get('Engine')==j]
        reference=next(o for o in mounts if o['Half']=='Far' and o['Layer']=='Blades')
        basis=np.asarray(reference.matrix_world.inverted_safe())
        stationary=[o for o in s.objects if o.type=='MESH' and o.name.startswith(f'E{j}  ')]
        assert len(stationary)>=15,(j,len(stationary))
        rotors=[o for o in mounts if o['Spool']!='Fixed']
        assert len(rotors)>=93
        groups={SHORT[q]:v for q,v in SPEED.items()}
        dist={};points={};tri={}
        for o in [*stationary,*rotors]:
            u=basis@np.asarray(o.matrix_world)
            v=xyz(o.data)@u[:3,:3].T+u[:3,3]
            r=np.hypot(*v[:,1:].T)
            dist[o]=(v[:,0].min(),v[:,0].max(),r.min(),r.max())
            points[o]=v.astype('f')
            t=np.empty((len(o.data.loop_triangles),3),dtype='i4')
            o.data.loop_triangles.foreach_get('vertices',t.ravel())
            tri[o]=t.tolist()
        def candidate(a,b):
            x1,x2,y1,y2=dist[a]
            u1,u2,v1,v2=dist[b]
            return x1<=u2+.0001 and x2>=u1-.0001 and y1<=v2+.004 and y2+.004>=v1
        def tree(o,phase):
            v=points[o]
            if phase:
                m=np.asarray(Matrix.Rotation(phase,3,'X'),dtype='f')
                v=v@m.T
            return BVHTree.FromPolygons(v.tolist(),tri[o],all_triangles=True,epsilon=0.)
        pairs=[(a,b) for a in rotors for b in stationary if candidate(a,b)]
        fixed={}
        found=Counter()
        for f in range(samples):
            active={}
            for a,b in pairs:
                if a not in active:
                    theta=groups[a['Spool']]*f*math.tau/(samples*11)
                    active[a]=tree(a,theta)
                if b not in fixed:fixed[b]=tree(b,0.)
                hits=active[a].overlap(fixed[b])
                if hits:found[(a['Piece'],b.name)]+=len(hits)
        for (a,b),hits in found.most_common():
            print('INTERFERENCE',j,hits,a,'at',b,flush=True)
        all_hits.update(found)
        print('E'+str(j),len(stationary),'installed structures',len(rotors),'driven parts',
          len(pairs)*samples,'BVH comparisons',len(found),'contact pairs',flush=True)
        total+=len(pairs)*samples
    print('Installation',total,'comparisons',len(all_hits),'contact pairs',flush=True)
    if strict:assert not all_hits,all_hits
    return all_hits

if __name__=='__main__':
    s=next(s for s in bpy.data.scenes if s.name.startswith('42 '))
    check(s,int(os.getenv('CONTACT','3')),os.getenv('STRICT')=='1',tuple(map(int,os.getenv('ENGINES','1234'))))
