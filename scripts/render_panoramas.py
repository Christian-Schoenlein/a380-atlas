"""Render the spherical tour in resumable batches using the packaged master."""
from pathlib import Path
import os,subprocess,ast
from PIL import Image,ImageStat
base=Path(__file__).resolve().parents[1]
os.chdir(base)
source=ast.parse(Path('scripts/panorama.py').read_text())
names=next(ast.literal_eval(node.value) for node in source.body if isinstance(node,ast.Assign) and getattr(node.targets[0],'id',None)=='targets')
folder=Path('build/panoramas')
model=os.getenv('MODEL','output/A380-841.blend')
def image(key):return folder/(key+'.png')
def test(name):
    with Image.open(image(name)) as f:
        assert f.size==(6144,3072),name
        thumb=f.resize((168,84))
        assert max(ImageStat.Stat(thumb).stddev)>10,name
        return thumb.tobytes()
if __name__=='__main__':
    todo=[n for n in names if not image(n).exists()]
    for start in range(0,len(todo),4):
        keys=todo[start:start+4]
        print('PANO batch',keys,flush=True)
        subprocess.run(['scripts/blender',model,'-P','scripts/panorama.py'],env=dict(os.environ,PANO=','.join(keys),SAMPLES='52',WIDTH='6144'),check=True)
        for key in keys:test(key)
    assert len(set(test(n) for n in names))==len(names)==16
    print(len(names),'distinct 6144px panoramas verified',flush=True)
