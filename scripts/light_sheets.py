"""Print inspection sheets directly from the captured WebGL frame buffers."""
import argparse,base64,json,zlib
from pathlib import Path
from PIL import Image,ImageDraw
from light_review import align,label,qa,sensor
from cabin_check import match,read,sample

navy='#0c1521'
white='#f6f7fa'
blue='#93bdd7'
grey='#a8b9ca'
gold='#ffcb6a'
columns=['Atlas   /   Original WebGL','Light   /   Live WebGL','Reference   /   Blender Cycles']


def compare(out,path,rows):
    w=852
    margin=42
    gap=6
    canvas=Image.new('RGB',(2*margin+3*w+2*gap,136+sum(row[1][0].height+60 for row in rows)),navy)
    pen=ImageDraw.Draw(canvas)
    pen.text((margin,30),'A380    /    D-AIMK                                         '+path.upper(),font=label(26),fill=blue)
    for i,name in enumerate(columns):
        pen.text((margin+i*(w+gap),86),name,font=label(31),fill=gold if i==1 else white)
    y=133
    for desc,line in rows:
        for i,img in enumerate(line):
            assert img.width==w and img.size==line[0].size
            canvas.paste(img,(margin+i*(w+gap),y))
        y+=line[0].height
        pen.text((margin,y+11),desc,font=label(24),fill=grey)
        y+=60
    canvas.save(out/(path+'.jpg'),quality=95,subsampling=0)


def gallery(viewer,dst,run):
    groups={'Aircraft':('25-21','01-01','02-08','27-02'),
            'Interior':('01-48','01-43','01-25','01-61','27-08'),
            'Mechanisms':('01-64','01-65','11-04','37-04','19-05')}
    for title,keys in groups.items():
        rows=[]
        for key in keys:
            name=next((viewer/'Gallery').glob(key+'  *.jpg')).stem
            imgs=sensor(key,['before-rtx',run,'blender'],852)
            rows.append((key+'    /    '+name[7:].lstrip(),imgs))
        compare(dst,title,rows)


def cabin(viewer,dst,run):
    roots=[qa/'seats-original',qa/run]
    frames=[read(r)[1]for r in roots]
    raw=(viewer/'Atlas/catalogue.js').read_text().split('=',1)[1]
    seats=json.loads(zlib.decompress(base64.b64decode(json.loads(raw))))['eyes']
    rows=[]
    for name in ['airfield-sit-1A','airfield-sit-21G','airfield-sit-52A',
                 'airfield-sit-76K','airfield-bed-22K','night-bed-1D']:
        sky,mode,code=name.split('-')
        desc='    /    '.join([code,seats[code]['cabin'],'Seated' if mode=='sit'else 'Bed',
                         'Daylight' if sky=='airfield'else 'Night'])
        ref,before,after=match(viewer,roots,[f[name]for f in frames],852)
        rows.append((desc,[before,after,ref]))
    compare(dst,'Passenger views',rows)

    def photograph(code,sky,w):
        f=frames[-1][sky+'-sit-'+code]
        return align([sample(roots[-1],f)],w)[0]

    letters='ABCDEFGHJK'
    # Every thumbnail occupies its real letter column, including the
    # empty columns of the three upper-deck cabins and staggered rows.
    w=248
    h=round(w*.575)
    dy=h+32
    inset=44
    numbered=sorted({(0 if p['deck']=='Upper'else 1,p['cabin'],int(code[:-1]))
                     for code,p in seats.items()},key=lambda p:(p[0],p[-1]))
    groups=len({(d,n)for d,n,_ in numbered})
    canvas=Image.new('RGB',(2*inset+10*(w+4)+52,inset*2+len(numbered)*dy+groups*78),navy)
    pen=ImageDraw.Draw(canvas)
    prev=None
    seen=set()
    y=inset
    for deck,section,num in numbered:
        if prev!=(deck,section):
            prev=deck,section
            count=sum(p['deck']==('Upper','Main')[deck] and p['cabin']==section for p in seats.values())
            title='    /    '.join(['A380',('Upper','Main')[deck]+' deck',section,str(count)+' seats','Daylight'])
            pen.text((inset,y+19),title,font=label(30),fill=blue)
            y+=78
        for i,letter in enumerate(letters):
            code=str(num)+letter
            if code not in seats:continue
            assert code not in seen and seats[code]['cabin']==section
            seen.add(code)
            x=inset+i*(w+4)+26*(i>=3)+26*(i>=7)
            canvas.paste(photograph(code,'airfield',w),(x,y))
            pen.text((x,y+h+3),code,font=label(18),fill=grey)
        y+=dy
    assert len(seen)==509
    canvas.save(dst/'Every seat.jpg',quality=92,subsampling=0)
    w=650
    h=round(w*.575)
    canvas=Image.new('RGB',(2*inset+4*(w+6),2*inset+89+10*(h+51)),navy)
    pen=ImageDraw.Draw(canvas)
    for j,key in enumerate(('airfield','cruise','twilight','night')):
        x=inset+j*(w+6)
        pen.text((x,inset+13),key.title(),font=label(39),fill=white)
        for i,letter in enumerate(letters):
            code='76'+letter
            y=inset+89+i*(h+51)
            canvas.paste(photograph(code,key,w),(x,y))
            pen.text((x,y+h+5),code+'    /    Economy',font=label(24),fill=blue)
    canvas.save(dst/'Row 76 lighting.jpg',quality=94,subsampling=0)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--viewer',type=Path,default=Path('build/delivery/A380 Light'))
    args.add_argument('--dest',type=Path)
    args.add_argument('--screens',default='edition-cameras')
    args.add_argument('--desktop',default='edition-people')
    opts=args.parse_args()
    target=opts.dest or opts.viewer/'Checks/Lighting'
    target.mkdir(exist_ok=True,parents=True)
    gallery(opts.viewer,target,opts.screens)
    cabin(opts.viewer,target,opts.desktop)
    print('Saved matched WebGL and Cycles frames, four skies over row 76 and all 509 seats to',target)
