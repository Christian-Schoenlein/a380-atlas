"""Dry assembly of opened and closed door leaves against the surrounding structure."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
leaves=[o for o in s.objects if 'leaf_id' in o]
shell=[o for o in items('01   Fuselage') if 'Cut skin' in o.name]
liner=[o for o in items('02   Cabin liners') if 'One-piece' in o.name]
inner=items('Port • Body frames')+items('Starboard • Body frames')
payload=[o for o in items('09   Lower deck • freight & cabin crew rest') if 'LD3' in o.name or 'pallet' in o.name]
test('hardware',leaves,shell+liner+payload)
test('frames',leaves,inner)
bay=[o for o in items('09   Lower deck • freight & cabin crew rest') if 'loading sill' in o.name or 'inner cargo' in o.name]
test('freight',bay,shell+liner+inner+payload)
if '19 • Open doors' in bpy.data.collections:
    bpy.context.window.scene=next(t for t in bpy.data.scenes if t.name.startswith('19 '))
    bpy.context.view_layer.update()
    tree.cache_clear();bounds.clear()
    moved=items('19 • Open doors')
    test('open',moved,shell+liner+inner+payload)
    test('opened leaves',moved,[o for o in items('01   Fuselage') if 'Fixed portal' in o.name or 'Freight portal' in o.name])
print('All door checks complete',len(leaves))

