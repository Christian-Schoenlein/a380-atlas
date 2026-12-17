"""Dry assembly of overhead services and the moulded cabin ceilings."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
ac=items('Cabin ventilation and wiring')
supply=[o for o in ac if 'Cabin outlets' not in o.name]
grilles=[o for o in ac if 'Cabin outlets' in o.name]
zones=set(o['zone'] for o in ac if 'zone' in o)
print(len(zones),'zones',sum(o.get('Air outlets',0) for o in ac),'outlets')
assert len(zones)==15
shell=[o for o in items('02   Cabin liners') if 'One-piece' in o.name]
interior=items("Cabin • Lavatories")+items("Stairs & flight deck approach")+items('Cabin • Partitions and crew stations')+items("Service • Galleys")
head=items('Upper • Headliners & overhead storage')+items('Main • Headliners & overhead storage')
structure=items('Floor structure')+[o for o in items('Upper • Cabin floor & side panels') if 'Carved' in o.name]
test('structure',ac,structure)
test('liners',supply,shell)
test('interior',ac,interior)
test('ducts',supply,head)
test('grilles',grilles,head)
test('trays',[o for o in ac if 'Harness' in o.name],[o for o in ac if 'zone' in o])
print('All services checks complete')
