"""Check the exhibit geometry independently of the retracted master."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
bpy.context.window.scene=s=next(c for c in bpy.data.scenes if c.name.startswith('22 '))
bpy.context.view_layer.update()
def pick(c):return [o for m in s.collection.children if m.name.startswith('22 •') and c in m.name for o in m.objects if o.type=='MESH']
flaps=[o for o in pick('High-lift flaps') if 'High lift device' in o]
nose=[o for o in pick('Nose devices') if 'cuff' not in o.name]
spl=pick('Ground spoilers')
tracks=pick('Fairings')
base=pick('03   Wings')
pylons=[o for o in pick('Engines') if 'Wing junction' in o.name or 'Fasteners, hinges' in o.name]
print('Parts',list(map(len,[flaps,nose,spl,tracks,base,pylons])))
assert len(flaps)==6 and len(spl)==16
for o in sorted(flaps+nose+tracks,key=lambda q:q.name):
    if 'Ground clearance in m' in o:
        mn=tree(o)[1][:,2].min()
        print(o.name,'min Z',mn,'expected',o['Ground clearance in m'])
        assert abs(mn-o['Ground clearance in m'])<.002
    if 'Span stations' in o:
        xyz=tree(o)[1]
        l,r=o['Span stations']
        low=[xyz[abs(abs(xyz[:,1])-w)<.016,2].min() for w in [l,r]]
        print(o.name,'heights',*[round(z,3) for z in low])
test('Fairings / flaps',flaps,tracks)
test('Moving / body',spl+flaps+[o for o in tracks if 'After' in o.name],nose+pick('04   Wing root')+pick('01   Fuselage')+pylons)
test('Nose',nose,pylons)
test('Trunnion envelope',flaps+tracks+spl,pick('Main gear bays')+pick('Landing gear'))
test('Fixed parts',flaps+nose+spl,[o for o in base if 'fixed wing' in o.name.lower() or 'glove' in o.name.lower() or 'Aileron' in o.name or 'cap' in o.name.lower()])
test('Deflected panels / retained internal fittings',flaps+nose,[o for o in base if 'tubes' in o.name or '• hydraulic' in o.name or '• EBHA' in o.name or ' • Integral' in o.name])
print('All wing display checks complete')

