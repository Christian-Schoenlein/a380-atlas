"""Batch the moving-camera version of the native twenty-four second flight."""
import os
from pathlib import Path
import render_motion as rm
from flight_path import LENGTH,ranges,frames

rm.frames=LENGTH
rm.rig=Path(os.environ.get('DEPARTURE_FILE','output/A380.blend'))
rm.movie=Path(os.environ.get('OUTPUT','output/A380 - Departure.mp4'))
rm.directory=Path(os.environ.get('FLY_REEL','build/climb-reel'))
rm.directory.mkdir(exist_ok=True,parents=True)
rm.env.update(DEST=str(rm.directory),NOISE=os.getenv('NOISE','.024'))
if __name__=='__main__':
    mode=os.getenv('MODE','all')
    run='scripts/flight_cine.py'
    if mode=='posters':rm.batch(frames(),run)
    else:
        if mode!='encode':
            for lo,hi,cut in ranges():
                for i in range(lo,hi,rm.budget):
                    rm.batch(range(i,min(i+rm.budget,hi)),run)
        rm.encode('Departure','D-AIMK  /  nine moving cameras, flexible wings and 22 retracting wheels')
