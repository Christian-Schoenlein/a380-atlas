"""Render the single, continuous walk with chapter marks on both decks.

Chop only the working sequence into contiguous, exact-frame-count GOPs.
Verify each part before discarding its scratch images to keep the disk
requirement independent of the length of the walk.
"""
from pathlib import Path
import hashlib,os,json,subprocess as sp,sys
import render_motion as rm

walk=Path('output/Cabin walk.blend')
route=Path('build/walk_path.json')
sections=Path('build/walk_chapters.json')
movie=Path('output/A380 - Cabin walk.mp4')
poses=json.loads(route.read_text())
n=len(poses['positions'])
assert poses['fps']==24
rm.rig=walk
rm.directory=Path(os.getenv('WALK_REEL','build/walk-reel'))
rm.directory.mkdir(exist_ok=True,parents=True)
rm.env.update(DEST=str(rm.directory),VERIFY='0',NOISE='.034')
# Keep a full-size still at the start of each chunk for visual inspection.
def form(start,stop):return rm.directory/f'part-{start:04d}-{stop-1:04d}.mp4'
command=['ffmpeg','-hide_banner','-nostdin','-v','error','-xerror','-y']
def verify(file,count,chapters=None):
    info=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries',
        'stream=width,height,duration,nb_frames,r_frame_rate:chapter=start_time,end_time:chapter_tags=title','-of','json',file]))
    d=info['streams'][0]
    assert (int(d['nb_frames']),d['width'],d['height'],d['r_frame_rate'])==(count,rm.W,rm.H,'24/1'),d
    assert abs(float(d['duration'])-count/24)<.001,d
    if chapters:
        assert len(info['chapters'])==len(chapters)
        for actual,(i,name) in zip(info['chapters'],chapters):
            assert name==actual['tags']['title']
            assert abs(float(actual['start_time'])-(i-1)/24)<.001
    sp.run([*command,'-i',file,'-map','0:v:0','-f','null','-'],check=True)

def chunk(start,stop):
    target=form(start,stop)
    if target.is_file():
        verify(target,stop-start)
        return target
    ids=range(start,stop)
    rm.batch(ids,script='scripts/walk_images.py')
    for i in ids:assert rm.test(i,True)
    tmp=target.with_suffix('.partial.mp4')
    sp.run([*command,'-framerate','24','-start_number',str(start),'-i',str(rm.directory/'%04d.png'),
        '-frames:v',str(stop-start),'-an','-map','0:v','-c:v','libx264','-threads','4','-preset','slow',
        '-vf','scale=out_color_matrix=bt709','-pix_fmt','yuv420p','-crf','14','-color_primaries','bt709',
        '-color_trc','bt709','-colorspace','bt709','-video_track_timescale','24000',tmp],check=True)
    verify(tmp,stop-start)
    tmp.replace(target)
    target.with_suffix('.json').write_text(json.dumps({
        i:hashlib.sha256(rm.filename(i).read_bytes()).hexdigest() for i in ids},indent=1)+'\n')
    for i in ids:
        if i!=start and i!=n and os.getenv('KEEP')!='1':rm.filename(i).unlink()
    print('Verified',target,stop-1,'/',n,flush=True)
    return target

def assemble(chunks,marks):
    sequence=rm.directory/'sequence.txt'
    sequence.write_text('ffconcat version 1.0\n'+''.join(f"file '{p.name}'\n" for p in chunks))
    chapters=rm.directory/'chapters.txt'
    end=[entry[0]-1 for entry in marks[1:]]+[n]
    chapters.write_text(';FFMETADATA1\ntitle=A380-841   /   Cabin walk\n'+''.join(
        f'[CHAPTER]\nTIMEBASE=1/24\nSTART={k-1}\nEND={to}\ntitle={label}\n' for (k,label),to in zip(marks,end)))
    output=movie.with_suffix('.building.mp4')
    sp.run([*command,'-f','concat','-safe','0','-i',sequence,'-i',chapters,'-map','0:v:0',
        '-map_metadata','1','-map_chapters','1','-c:v','copy','-movflags','+faststart',output],check=True)
    verify(output,n,marks)
    output.replace(movie)
    print('Decoded all',n,'frames,',len(marks),'chapters,',movie,movie.stat().st_size,'bytes',flush=True)

if __name__=='__main__':
    marks=json.loads(sections.read_text())
    size=int(os.getenv('BATCH','48'))
    assert walk.is_file() and all(j[0]<k[0] for j,k in zip(marks,marks[1:]))
    if os.getenv('MODE')=='verify':verify(movie,n,marks)
    else:
        results=[chunk(i,min(i+size,n+1)) for i in range(1,n+1,size)]
        assemble(results,marks)
