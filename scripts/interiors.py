"""Fitted screens and rear bulk compartment. Intersections use as-built triangles."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
import io,contextlib,re
checks=io.StringIO()
with contextlib.redirect_stdout(checks):
    screens=[o for o in s.objects if 'Facing seat' in o]
    assert len(screens)==12
    for o in screens:
        seat=s.objects[o['Facing seat']]
        assert seat['travel_class']=='Business' and not o.hide_render
        assert .1<seat.location.x-o.location.x<1.
    side=items('02   Cabin liners')
    furniture=items('Cabin • Partitions and crew stations')
    test('seat console',screens,items('Seats • Upper')+items('Service • Galleys')+items('Cabin • Lavatories')+side)
    test('console trim',screens,furniture+items('Upper • Cabin floor & side panels')+items('Upper • Headliners & overhead storage'))
    freight=items('09   Lower deck • freight & cabin crew rest')
    fixed=items('Starboard • Body frames')+[o for o in items('01   Fuselage') if 'Cut skin' in o.name]
    doors=[o for o in s.objects if o.get('leaf_id')=='C3']
    trim=[o for o in freight if 'hatch returns' in o.name]
    baggage=[o for o in freight if 'baggage' in o.name or 'nylon webbing' in o.name]
    assert len(trim)==1 and len(doors)==2 and len(baggage)>=2
    test('bulk compartments',doors+trim,baggage+side+fixed)
    test('lining',doors,trim+[o for o in freight if 'BULK' in o.name and o not in doors])
result=checks.getvalue()
print(result,flush=True)
if not os.getenv('REPORT_ONLY'):assert not re.search(r' [1-9][0-9]* contacts',result)
