"""Additional fit tests for the underfloor installation and fairings."""
import sys
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
cargos=items("09   Lower deck • freight & cabin crew rest")
air=items("11   Airframe")
wings=items("03   Wings")
gear=items("Landing gear")
tech=items('Centre wing box & environmental control')
glass=[o for o in items('01   Fuselage') if 'pane' in o.name or 'bonded' in o.name or 'Pressure' in o.name or 'seal' in o.name]
within=items('02   Cabin liners')
tanks=items('Water and waste tanks')
struc=items('Port • Body frames')+items('Starboard • Body frames')
inside=items('Flight deck')+items('Forward electronics & radome')
back=items('Section 19   •   Tail services & auxiliary power')
base=items("Floor structure")
tr=items('Stairs & flight deck approach')
floor=[o for c in ['Main','Upper'] for o in items(c+' • Cabin floor & side panels') if 'Carved' in o.name]
test('water',tanks,cargos+gear+wings+within+floor+tech+struc)
test('aft',back,air)
test('front',inside,air)
test('shell',glass+within,struc)
test('trunks',struc,cargos)
test('stairs',base,tr+cargos)
test('Fuselage',struc,[o for o in items('01   Fuselage') if 'Cut skin' in o.name])
print('All system checks complete')

