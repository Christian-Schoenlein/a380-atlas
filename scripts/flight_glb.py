"""One portable, independent airborne model. Shared geometry remains instanced."""
from pathlib import Path
import os,json
from aircraft_glb import Composite,File
os.chdir(Path(__file__).resolve().parents[1])
parked=json.loads(Path('build/catalogue.json').read_text())['items']
cruise=json.loads(Path('build/flight.json').read_text())
counts=cruise['counts']
base=File('output/A380-841.glb')
new=File('build/flight.glb')
out=Composite('A380-841   /   In flight',preserve_datablocks=True)
for part in cruise['items']:
    if 'original' in part:
        part=parked[part['original']]
        file,mesh=base,part['mesh']
    elif 'shared' in part:file,mesh=base,part['shared']
    else:file,mesh=new,part['mesh']
    n=out.component(file,mesh,part['name'],out.group(part['path']),part.get('matrix'),part.get('props'))
g=out.group(['Camera positions'])
for j,v in enumerate(cruise['scenes']['24']['cameras']):
    c=out.camera(g,f'{j+1:02}   '+v['name'],v['world'],v['lens'])
    out.doc['nodes'][c]['extras']={'lensShift':[v['sx'],v['sy']]}
out.doc['scenes'][0]['extras']={
  'Model':'Airbus A380-841   D-AIMK',
  'Configuration':'Cruise. Wheels stowed with doors fitted. Separate flight file with editable skies and undercarriage views available.',
  'Scope':'Illustrative wing loading, airframe clearances and support details.'}
assert len(out.doc['meshes'])==counts['unique'],(len(out.doc['meshes']),counts['unique'])
assert out.tri==counts['triangles'] and out.unique==counts['unique_triangles']
assert len({n.get('extras',{}).get('seat_id') for n in out.doc['nodes'] if 'seat_id' in n.get('extras',{})})==509
out.write('output/Portable/A380-841 in flight.glb')
