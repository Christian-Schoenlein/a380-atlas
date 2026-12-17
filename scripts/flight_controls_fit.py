"""Dry assembly of the mechanisms inside the four kinds of wing cover."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
for side in ('Port','Starboard'):
    controls=items(side+' • Flight control mechanisms')
    ribs=items(side+' • Edge structure')
    moving=items(side+' • Flight controls')
    covered=items(side+' • Wing box & fairings')
    spar=items(side+' • Wing structure')
    tracks=items(side+' • High-lift mechanisms')
    if side=='Port':
        for ob in controls:
            tri,xyz,_=tree(ob)
            print(ob.name,xyz.mean(0).round(3))
    assert len(controls)==14 and sum(o['Kind']=='EHA' for o in controls)==2 and sum(o['Kind']=='EBHA' for o in controls)==2
    test(side+' / controls',controls,moving+covered)
    test(side+' / rib edges',ribs,moving+covered)
    test(side+' / drive to web',controls,ribs)
    test(side+' / drive clearance',controls,controls)
    test(side+' / actuators',controls,tracks)
    test(side+' / ribs at tracks',ribs,tracks)
    test(side+' / spar',ribs,[o for o in spar if 'Spar webs' in o.name])
print('All wing checks complete')

