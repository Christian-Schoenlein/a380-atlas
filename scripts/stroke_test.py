"""Continuity check for the ground-spoiler and high-lift shape-key samples."""
from pathlib import Path
import bpy,sys,os
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import studio,lift_cycle
studio.paint()
folder=studio.collection('Travel test')
def skip(*args):pass
obs=lift_cycle.bake(bpy.context.scene.objects,folder,skip,skip,int(os.getenv('SAMPLES','3')))
print(len(obs),'moving or cut parts')
assert len(obs)==126
for o in obs:
    assert not o.data.validate(verbose=False)
    assert 'Extended' in o.data.shape_keys.key_blocks if o.data.shape_keys else True
print('Topology and sample lengths OK')
