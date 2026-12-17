"""Forward quarters against the liner and other installed fittings."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
fd=items('Flight deck')
seats=[o for o in fd if 'Observer station' in o.name]
rooms=items('Flight crew accommodation')
skin=items('01   Fuselage')
eq=items('Forward electronics & radome')
frame=items('11   Airframe')
others=items('02   Cabin liners')+items('Stairs & flight deck approach')+items('Main • Headliners & overhead storage')
test('mounts',rooms,fd)
test('seats',seats,[o for o in fd if o not in seats],.0035)
test('liners',rooms,skin+frame+others+eq)
if bpy.data.collections.get('Flight deck frames'):
    forms=items('Flight deck frames')
    test('formers',forms,fd+skin+eq+rooms+others)
print('Forward checks complete')

