"""Geometry acceptance checks. Called by seats_test.py in the project Blender wrapper."""
from collections import defaultdict, Counter
import numpy as np
from pathlib import Path
import bpy
import section


def report(seats,qa):
    expected=Counter({'First':8,'Economy':371,'Business':78,'Premium Economy':52})
    assert Counter(o['travel_class'] for o in seats.values())==expected
    assert len({o['seat_id'] for o in seats.values()})==509
    assert all(not o.modifiers and len(o.children)==1 for o in seats.values())
    assert all(i.packed_file for i in bpy.data.images if '/assets/seats/' in i.filepath)
    out=[];bounds={};meshpts={};triangles=0
    rows=defaultdict(list)
    worst=[]
    for id,o in seats.items():
        row=int(id[:-1])
        rows[row].append(id)
        mats=[]
        for ob in (o,*o.children):
            m=ob.data
            if m not in meshpts:
                arr=np.empty(len(m.vertices)*3,np.float32)
                m.vertices.foreach_get('co',arr)
                meshpts[m]=arr.reshape(-1,3)
            mat=np.array(ob.matrix_world)
            mats.append(meshpts[m]@mat[:3,:3].T+mat[:3,3])
            triangles+=len(m.loop_triangles)
        pts=np.concatenate(mats)
        assert np.isfinite(pts).all()
        bounds[id]=np.array([pts.min(0),pts.max(0)])
        if id[-1] in 'AK':
            # Conservative envelope. For each 2 cm Z band evaluate half-breadth
            # at the extrema of X and Z, including 194 mm of lining and shade trim.
            for bucket in np.unique((pts[:,2]*50).astype(int)):
                q=pts[(pts[:,2]*50).astype(int)==bucket]
                if max(abs(q[:,1]))<(2.35 if o.location.z>7 else 2.7):continue
                xx=q[:,0];zz=q[:,2]
                dist=min(section.half(x,z) for x in [xx.min(),xx.max()] for z in [zz.min(),zz.max()])-.194-max(abs(q[:,1]))
                worst.append((dist,id,round(float(zz.max()),3)))
    minima={}
    for d,k,z in sorted(worst):
        if k not in minima:minima[k]=round(float(d),4),z
    assert min(worst)[0]>0,min(worst)
    print('Triangles',triangles,'including markers. Conservative liner limits:',sorted(worst)[:8],flush=True)
    def span(block,axis=0):
        vals=np.concatenate([bounds[id] for id in block])[:,axis]
        return vals.min(),vals.max()
    def fmt(block,axis=0):
        a,b=span(block,axis)
        return f'{a:.4f}..{b:.4f}'
    def group(lst,letters):
        return [i for r in lst for i in rows[r] if i[-1] in letters]
    def planrow(block):
        side=group(block,'ABCHJK')
        center=group(block,'DEFG')
        x=fmt(side) if side else '—'
        dx=fmt(center) if center else '—'
        sy=span([i for i in side if i[-1] in 'ABC'],1) if side else None
        cy=span(center,1) if center else None
        return '  '.join((f'{x:17}',f'{dx:17}',f'{abs(sy[1]):.4f}..{abs(sy[0]):.4f}' if sy else '—',
                         f'{cy[1]:.4f}' if cy else '—',f'{(-sy[1]+cy[1])*.5:.4f}' if sy and cy else '—'))
    out.append('D-AIMK  •  Lufthansa classic A380-800  •  from final linked meshes incl. arm labels. Metres.')
    out.append('X=0 nose, +X aft. Y<0 port. Aisle centres at ±Y. Z main 5.15 upper 7.90.')
    out.append('Rows & omissions traced from ref/lh.pdf, with stations estimated via door centres (ref/p56), widths derived from p49, p50. Not a certified LOPA.')
    out.append('Last upper triple identified as 99D/E/G per passenger reports and seat listings. LH plan has no individual letters for those three.')
    out.append('https://www.reddit.com/r/Lufthansa/comments/1tbve5z/a380_upper_deck_row_99/')
    out.append('https://seatmap.live/airlines/lufthansa/airbus-a380-800')
    for deck,match in [('Main',lambda r:50<=r<=94),('Upper',lambda r:r<50 or r>=95)]:
        keys=[i for i in seats if match(int(i[:-1]))]
        out.append(f'{deck} • {len(keys)} places   X {fmt(keys)}   Y {fmt(keys,1)}   Z {fmt(keys,2)}')
    out.append('Occupied ranges include all seat backs, stationery, arm panels, shells and First ottomans.')
    out.append('Group aisle is the tightest envelope over that section. See row detail for local aisle centres. Separate monuments, stairs and bins excluded.')
    out.append('              X sides            X centre           |Y| sides          |Y|ctr   aisle')
    for label,a,b in [('W 50..57',50,57),('Y 60..74',60,74),('Y 75..87',75,87),('Y 88..94',88,94),('F 1..2',1,2),('C 10..20',10,20),('C 21..24',21,24),('Y 95..99',95,99)]:
        out.append(f'{label:12}  '+planrow(range(a,b+1)))
    out.append('Dimensions of complete assemblies. W and Y armrest ownership alternates at block ends.')
    for cl in expected:
        names=[i for i,o in seats.items() if o['travel_class']==cl and abs(o.rotation_euler.z)<1e-4]
        dims=np.array([bounds[i][1]-bounds[i][0] for i in names])
        dims[:,2]=[bounds[i][1,2]-seats[i].location.z for i in names]
        out.append(cl+'   '+'  '.join(f'{axis} {min(v):.4f}..{max(v):.4f}' for axis,v in zip('LWH',dims.T)))
    out.append('Row detail     X sides            X centre           |Y| sides       |Y|ctr   aisle')
    for row in sorted(rows):
        out.append(f'{row:02} {"".join(sorted(i[-1] for i in rows[row])):10} '+planrow([row]))
    out.append('Per-place origin & extents in metres, rotation about Z in degrees.')
    out.append('ID       X       Y       Z    yaw         X bounds           Y bounds           Z bounds')
    for row in sorted(rows):
        for i in sorted(rows[row]):
            o=seats[i];x,y,z=o.location
            out.append(f'{i:3} {x:7.3f} {y:7.3f} {z:7.3f} {np.degrees(o.rotation_euler.z):7.3f}   {fmt([i]):17}  {fmt([i],1):17}  {fmt([i],2)}')
    (qa.parent/'seat_layout.txt').write_text('\n'.join(out)+'\n')
