from ingest import *
import numpy as np
views=[{}, {}, {}]
for i,p in enumerate(paths):
 x,y=p[0]
 if x<50 and y>-14:
  views[0][i]=np.array([(a+35.769047,b+11.627709) for a,b in p])
 if x>50 and y>-14:
  views[1][i]=np.array([(a-95.731602,b+11.6245) for a,b in p])
 if x>50 and y<-20:
  views[2][i]=np.array([(b+97.159475,95.731602-a) for a,b in p])
side,front,top=views
def intersect(view,q,axis=0,unm=0.0001):
 found=[]
 for k,arr in view.items():
  if arr[:,axis].min()-unm<=q<=arr[:,axis].max()+unm:
   for s,e in zip(arr[:-1],arr[1:]):
    a=s[axis];b=e[axis]
    if min(a,b)<=q<=max(a,b):
     v=s[1-axis]+(q-a)/(b-a)*(e[1-axis]-s[1-axis]) if a!=b else min(e[1-axis],s[1-axis])
     found.append((round(float(v),5),k))
 return sorted(found)
def ext(view,axis=0,a0=0,a1=999,b0=-999,b1=999,minimum=.5):
 for k,arr in view.items():
  aa,bb=arr[:,axis],arr[:,1-axis]
  a,b,c,d=aa.min(),aa.max(),bb.min(),bb.max()
  if not (a1<a or a0>b or b1<c or b0>d) and max(b-a,d-c)>minimum:
   print(k,len(arr),round(a,4),round(b,4),round(c,4),round(d,4))
if __name__=='__main__':
 draw('nose',side.values(),0,3,10,11,120,1,2)
 draw('nosetop',top.values(),0,-4,10,4,120,1,2)
 draw('front',front.values(),-5,0,5,12,100,1,2)
 draw('side',side.values(),0,0,73,25,24,5)
 draw('wing',top.values(),10,0,56,41,31,2,2)
 draw('aft',side.values(),48,1,74,25,48,2,2)
