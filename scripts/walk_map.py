"""Walking clearances measured from the actual parked airframe and furnishings."""
from pathlib import Path
import math,sys,os,ctypes as ct,json,subprocess
import numpy as np,cv2
from gltf_read import File
from collections import Counter
import base64,zlib
root=Path(__file__).resolve().parents[1]
os.chdir(root)
index=json.loads(Path('build/catalogue.json').read_text())
objects=index['items'];ids=index['scenes']['01']['items']
ORIGIN=np.array([5.,-3.6])
STEP=.02
W=2650
H=360
FLOORS=[5.15,7.9]
SECTIONS=[(-.024,.018),(.064,.413),(.412,1.228),(1.228,1.494),(1.494,1.68)]
N=len(SECTIONS)
bands=np.array([np.array(SECTIONS)+f for f in FLOORS],dtype='f')
scratch=Path('build/passages')
scratch.mkdir(parents=True,exist_ok=True)

def build():
    src=Path('scripts/walk_raster.cpp')
    binary=scratch/'raster.so'
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',str(src),'-o',str(binary)],check=True)
    lib=ct.CDLL(str(binary))
    draw=lib.draw;draw.restype=None
    P=ct.c_void_p
    draw.argtypes=[P,P,ct.c_int,ct.c_int,P,ct.c_int,ct.c_int,ct.c_int,P]
    cells=np.zeros((2,N,H,W),'i4')
    file=File('output/A380-841.glb')
    tri=0
    for i in ids:
        obj=objects[i]
        m=file.meshes[obj['mesh']]
        T=np.asarray(obj.get('matrix',np.eye(4)),dtype='f').reshape(4,4).T
        for p in m['primitives']:
            a=file.acc[p['attributes']['POSITION']]
            lower,upper=a['min'],a['max']
            g=T[:3,:3]*np.asarray(lower)
            h=T[:3,:3]*np.asarray(upper)
            lo=np.minimum(g,h).sum(axis=1)+T[:3,3]
            hi=np.maximum(g,h).sum(axis=1)+T[:3,3]
            if hi[0]<5. or lo[0]>58. or lo[1]>3.6 or hi[1]<-3.6:continue
            if hi[2]<bands[0,0,0] or lo[2]>bands[-1,-1,-1] or (lo[2]>bands[0,-1,-1] and hi[2]<bands[-1,0,0]):continue
            pts=np.require(file.get(p['attributes']['POSITION'])@T[:3,:3].T+T[:3,3],dtype='f',requirements=['C','W'])
            pts[:,:2]-=ORIGIN
            pts[:,:2]/=STEP
            indices=np.ascontiguousarray(file.get(p['indices']),dtype='u4')
            draw(pts.ctypes.data,indices.ctypes.data,indices.size,i+1,bands.ctypes.data,2*N,W,H,cells.ctypes.data)
            tri+=indices.size//3
    np.save(scratch/'cells.npy',cells)
    print('Rasterized',tri,'triangles in',len(ids),'placements')
    return cells

def point(y,x):return ((x+.5)*STEP+ORIGIN[0],(y+.5)*STEP+ORIGIN[1])
def address(x,y):
    i,j=np.floor((np.array([x,y])-ORIGIN)/STEP).astype(int)
    return j,i
def margins(cells):
    a=[]
    for j,row in enumerate(cells):
        mats=[]
        for k,raster in enumerate(row):
            safe=raster==0 if k else raster>0
            safe[:,0]=safe[:,-1]=safe[0,:]=safe[-1,:]=False
            dist=cv2.distanceTransform(safe.astype('u1'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
            mats.append(np.maximum(0,(dist-.71)*STEP))
        a.append(mats)
    return np.array(a)
def regions(mask):
    n,labels,stat,pts=cv2.connectedComponentsWithStats(mask.astype('u1'),connectivity=4)
    rect=[]
    for l in list(np.argsort(stat[1:,4])[::-1]+1):
        a,b,w,h,n=stat[l]
        if n<300:break
        rect.append((l,n,point(b,a),point(b+h-1,a+w-1)))
    return labels,rect
def view(mask,dist,label):
    groups,stats=regions(mask)
    pic=np.zeros((H,W,3),'u1')
    pic[:]=[35,29,25]
    pic[dist[0]>.005]=[69,58,50]
    pic[dist[0]>.022]=[78,68,58]
    pic[(dist[2]>.01)&(dist[0]>.04)]=[99,88,78]
    for i,(l,n,lo,hi) in enumerate(stats):
        pic[groups==l]=[(167,216,185),(122,196,239),(231,190,126),(217,124,187),(133,123,238),(241,159,0),(83,250,169),(193,193,118)][i%8]
    for x in range(6,58,2):
        j,i=address(x,0.)
        pic[::5,i]=[48,54,112]
        cv2.putText(pic,str(x),(i-9,H-4),cv2.FONT_HERSHEY_SIMPLEX,.45,(239,241,247))
    cv2.imwrite(f'qa/{label}.png',pic)
    print(label,len(stats),'areas')
    for l,n,a,b in stats[:9]:print(' ',l,round(n*STEP*STEP,2),tuple(round(float(x),2) for x in a),tuple(round(float(x),2) for x in b))
# A floor cell is reachable only if the entire column clears a footprint
# in each height band. Keep the connected component spanning the cabin.
THRESHOLD=np.array((.096,.10,.145,.14,.101),dtype='f')
def pathset(d):
    ok=np.all(d>THRESHOLD[:,None,None],axis=0)
    labels,stats=regions(ok)
    m=labels==stats[0][0]
    assert stats[0][1]*STEP**2>53
    return ok,m

def stairs():
    # Landings approach each end at constant height. Ease the first and
    # last rise over half a tread. The rear stair has a circular centre.
    paths=[]
    rise=2.75/15
    for curved in [False,True]:
        points=[]
        radius=(.652+1.676)*.5
        span=np.pi*radius if curved else 10.946-7.026
        pitch=span/14
        pre,post=(.38,.38) if curved else (.245,.313)
        for t in np.linspace(-pre,span+post,199):
            dist=max(0,min(span,t))
            if curved:
                a=-math.pi*.5+dist/radius
                x=55.27+radius*np.cos(a)-abs(t-dist)
                y=radius*np.sin(a)
                yaw=a+math.pi*.5
            else:
                x=7.026+t;y=0;yaw=0.
            u=(t/pitch+.5)/15
            def smooth(s):
                k=.072
                if s<=-k:return 0.
                if s<k:return (s+k)**2/(4*k)
                if s<1-k:return s
                if s<1+k:return 1-(1-s+k)**2/(4*k)
                return 1.
            z=5.15+1.546+2.75*smooth(u)
            points.append([round(float(v),5) for v in (x,y,z,yaw)])
        points[0][2]=6.696
        points[-1][2]=9.446
        paths.append(points)
    return paths
def publish(cells,clear):
    decks=[]
    chair=np.array([False]+['seat_id' in o.get('props',{}) for o in objects])
    legs=stairs()
    for k,d in enumerate(clear):
        ok,m=pathset(d)
        view(ok,d,'passages'+str(k))
        for st in legs:
            x,y=st[-1 if k else 0][:2]
            assert m[address(x,y)],(k,x,y)
        occupancy=np.zeros((H,W),dtype='u1')
        occupancy[d[0]>.02]=1
        occupancy[cells[k,2]!=0]=2
        occupancy[chair[cells[k,2]]]=3
        occupancy[m]=4
        occupancy[d[0]==0]=0
        # A compact eight-bit distance field supports smooth wall sliding.
        openness=cv2.distanceTransform(m.astype('u1'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
        pixels=np.uint8(np.round(np.minimum(openness*4,255)))
        for row in (pixels,occupancy):
            assert row.shape==(H,W)
        def pack(row):return base64.b64encode(zlib.compress(row.tobytes(),9)).decode()
        decks.append(dict(clearance=pack(pixels),plan=pack(occupancy)))
        print(k,'walkable',round(m.sum()*STEP**2,3),'m2',flush=True)
    records=dict(origin=ORIGIN.tolist(),step=STEP,width=W,height=H,stairs=legs,decks=decks,eyes=[6.696,9.446])
    Path('build/walk.json').write_text(json.dumps(records,separators=(',',':'),allow_nan=False))

if __name__=='__main__':
    cells=np.load(scratch/'cells.npy') if os.getenv('REUSE') else build()
    clear=margins(cells)
    np.save(scratch/'margins.npy',clear)
    publish(cells,clear)
