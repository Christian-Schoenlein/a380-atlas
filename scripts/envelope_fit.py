"""Check external fittings against the pressurised cabin and the cargo rooms."""
import sys
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
cargos=items("09   Lower deck • freight & cabin crew rest")
wings=items("03   Wings")
within=items('02   Cabin liners')
struc=items('Port • Body frames')+items('Starboard • Body frames')
inside=items('Flight deck')+items('Stairs & flight deck approach')
floor=[o for c in ['Main','Upper'] for o in items(c+' • Cabin floor & side panels')]
overhead=[o for c in ['Main','Upper'] for o in items(c+' • Headliners & overhead storage')]
crowd=items('Seats • Main')+items('Seats • Upper')
gates=items('Cabin • Lavatories')+items('Service • Galleys')+items('Cabin • Partitions and crew stations')
ext=items('05   Empennage')+items('06   Aerials & exterior lighting')+items('04   Wing root & fairing')+items('Main gear bays')+items('Centre wing box & environmental control')
test('headroom',ext,overhead+within+gates+inside+floor)
test('crown',ext,struc)
test('holds',ext,cargos)
test('wing roots',wings,cargos+floor+within+gates+inside)
test('root brackets',wings,struc)
test('seats',ext,crowd)
print('All envelope checks complete')

