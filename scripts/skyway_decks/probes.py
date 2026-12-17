"""Pack the precomputed cabin irradiance field for hardware-filtered lookup."""
from pathlib import Path
import hashlib
import subprocess
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

def bake(root,qa,dest,import_probes=False):
    # A Linux render host can supply the same raw field via bake.sh. The key
    # tracks the exact occluder stream, lighting kernel and ray traversal.
    source=qa/'probes.raw'
    signature=qa/'probes.sha256'
    key=hashlib.sha256()
    for path in [qa/'rays.in',root/'scripts/pocket_bake.cpp',Path(__file__).with_name('field.cpp')]:
        key.update(path.read_bytes())
    tag=key.hexdigest()
    valid=source.is_file() and signature.is_file() and signature.read_text()==tag
    if not valid and not import_probes:
        subprocess.run(['bash','scripts/skyway_decks/bake.sh',str(qa)],cwd=root,check=True)
    data=np.fromfile(source,'u1').reshape(8,72,7,576,3).transpose(0,2,1,3,4).reshape(56,72,576,3)
    signature.write_text(tag)
    # Denoise in volume space, never across tile seams in the flattened grid.
    field=gaussian_filter(data,(.54,.56,.52,0),mode='nearest',truncate=3)
    atlas=field.reshape(8,7,72,576,3).transpose(0,2,1,3,4).reshape(576,4032,3)
    Image.fromarray(atlas).save(dest/'light.webp',quality=75,method=4)
