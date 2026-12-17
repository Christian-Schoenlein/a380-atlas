import os, json
from PIL import Image,ImageDraw
if not os.path.exists("ref/paths.json"):
 import ezdxf, ezdxf.path
 doc=ezdxf.readfile('ref/ac.dxf')
 paths=[]
 for entity in doc.modelspace():
  path=ezdxf.path.make_path(entity)
  coords=[[round(c.x/1000,6),round(c.y/1000,6)] for c in path.flattening(0.55)]
  if len(coords)>1: paths.append(coords)
 json.dump(paths,open('ref/paths.json','w'))
paths=json.load(open('ref/paths.json'))
def draw(fn,paths,x0,y0,x1,y1,res,step,wide=1):
 im=Image.new("RGB",(round((x1-x0)*res),round((y1-y0)*res)),"white")
 d=ImageDraw.Draw(im)
 def pt(x,y):return round((x-x0)*res),round((y1-y)*res)
 for x in range(int(x0)-step,int(x1)+1):
  if x%step: continue
  d.line([pt(x,y0),pt(x,y1)],'#dfecf3')
  for y in range(int(y0)-step,int(y1)+1):
   if y%step: continue
   d.line([pt(x0,y),pt(x1,y)],'#dfecf3')
   if (x//step)%5==0 or (y//step)%5==0:d.text(pt(x,y),f'{x},{y}',fill='#83aec9')
 for p in paths:
  d.line([pt(x,y) for x,y in p],'#15213c',width=wide)
 im.save('qa/'+fn+'.png')
if __name__=='__main__':draw('cad',paths,-38,-100,138,15,9,10)
