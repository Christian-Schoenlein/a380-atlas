"""Lay out a continuous walk on the measured deck masks, including both stairs."""
from pathlib import Path
import math,json,numpy as np,cv2,os
from scipy.ndimage import gaussian_filter1d
from skimage.graph import route_through_array
from walk_map import ORIGIN,STEP,address,margins,pathset,stairs,scratch,W,H
from scipy.spatial import cKDTree
root=Path(__file__).resolve().parents[1]
os.chdir(root)
grids=np.load(scratch/'margins.npy')
walkable=[pathset(d)[1] for d in grids]
steps=[np.array(s) for s in stairs()]
zed=np.array([6.696,9.446])
def pathlen(a):
    return np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
def interpolate(t,a,q):
    return np.stack([np.interp(q,t,v) for v in a.T],axis=-1)
def ix(a):
    i,j=np.floor((a[:,:2]-ORIGIN)/STEP).astype(int).T
    return j,i
def nav(k,pins):
    mask=walkable[k]
    dist=cv2.distanceTransform(mask.astype('u1'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)*STEP
    cost=np.where(mask,1.+.139**2/(.024+dist)**2,np.inf)
    line=[]
    for a,b in zip(pins,pins[1:]):
        assert mask[address(*a)] and mask[address(*b)],(k,a,b)
        i,j=address(*a);y,x=address(*b)
        x0=min(j,x)-44;x1=max(j,x)+44
        x0=max(x0,0)
        sub=cost[:,x0:x1]
        marks,_=route_through_array(sub,(i,j-x0),(y,x-x0))
        v=np.array(marks)[:,::-1]+[x0,0]
        v=ORIGIN+(v+.5)*STEP
        v[0]=a;v[-1]=b
        line.extend(list(v[:-1]))
    line.append(b)
    polygon=np.array(line)
    length=pathlen(polygon)
    v=interpolate(length,polygon,np.linspace(0,length[-1],1+int(length[-1]/.008)))
    result=v.copy()
    # Relax the raster route into curves, using wider blends in open lobbies
    # and retaining the exact route wherever there is a narrow pinch point.
    for scale in [.025,.052,.095,.15,.23,.33,.44,.62]:
        p=gaussian_filter1d(v,scale/.008,axis=0,mode='nearest')
        permitted=dist[ix(p)]>np.minimum(.068,dist[ix(v)]*.69)
        bad=~permitted
        fade=np.minimum(1,cv2.distanceTransform((~bad)[:,None].astype('u1'),cv2.DIST_L2,3)[:,0]*.008/(scale+.131))
        edge=np.minimum(np.arange(len(v)),np.arange(len(v))[::-1])
        fade=np.minimum(fade,np.minimum(1,edge*.008/.31))
        result+=(p-result)*fade[:,None]
        assert mask[ix(result)].all(),(k,scale,len(v),result[~mask[ix(result)]][0])
    result[0]=pins[0];result[-1]=pins[-1]
    result=np.column_stack([result,np.full(len(result),zed[k])])
    print('Route',k,'length %.3f m, minimum raster margin %.3f m'%(pathlen(result)[-1],dist[ix(result)].min()))
    return result

def route():
    start=nav(0,[(6.695,-2.324),steps[0][0,:2]])
    above=nav(1,[steps[0][-1,:2],(14.55,1.30),(27.,.98),(42.5,.97),(50.32,1.25),steps[1][-1,:2]])
    main=nav(0,[steps[1][0,:2],(51.5,-1.29),(37.,-1.31),(26.,-1.31),(11.3,-1.56),(6.69,-1.56),(6.695,-2.324)])
    parts=[start,steps[0][:,:3],above,steps[1][::-1,:3],main]
    cuts=[0]+list(np.cumsum([pathlen(p)[-1] for p in parts]))
    world=np.concatenate([p[:-1] for p in parts]+[parts[-1][-1:]])
    output={}
    for k in range(2):
        pic=cv2.imread(f'qa/passages{k}.png')
        for p in parts:
            if np.all(np.abs(p[:,2]-zed[k])<.001):
                rc=np.column_stack(ix(p))[:,::-1].astype('i4')
                cv2.polylines(pic,[rc],False,(28,75,201),3,cv2.LINE_AA)
        cv2.imwrite(f'qa/walk-map{k}.png',pic)
    u=pathlen(world)
    distance=np.linspace(0,u[-1],math.ceil(u[-1]*125))
    path=interpolate(u,world,distance)
    segment=np.searchsorted(cuts[1:-1],distance)
    print('Route divisions',np.round(cuts,2),'m',flush=True)
    # Aim a smooth camera through the turn before entering each stair. The
    # lateral view changes are independent of the actual collision path.
    tangent=gaussian_filter1d(path,48,axis=0,order=1,mode='nearest')
    az=np.unwrap(np.arctan2(tangent[:,1],tangent[:,0]))
    tilt=np.arctan2(tangent[:,2],np.linalg.norm(tangent[:,:2],axis=1))
    pitch=tilt*.82-np.radians(9.)
    x=path[:,0]
    def accent(angle,scope,centre,width):
        return np.radians(angle)*(segment==scope)*np.exp(-.5*((x-centre)/width)**2)
    for a,w,b,c in [(21,2,13.8,.89),(-23,2,15.62,.94),(-18,2,20.44,.95),(16,2,24.9,1.07),
                    (-17,2,30.52,1.73),(19,2,35.28,1.7),(-18,2,42.71,1.24),(22,2,50.96,1.11),
                    (-14,4,50.13,1.39),(12,4,46.84,.89),(-11,4,40.31,1.52),(17,4,36.57,1.1),
                    (13,4,29.,1.16),(-18,4,23.13,1.93),(19,4,16.695,1.01),(-17,4,11.86,1.19)]:
        az+=accent(a,w,b,c)
    pitch+=accent(-5,2,13.92,1.1)+accent(-5,4,11.84,1.05)+accent(-4,2,25.9,1.5)
    # On a spiral stair the human eye anticipates the next treads. Looking
    # directly along the tangent only shows the outer wall.
    def blend(v):
        t=np.clip(v,0.,1.)
        return t*t*(3-2*t)
    around=blend((distance-cuts[3]+1.06)/1.84)*blend((cuts[4]-.11-distance)/2.21)
    az-=np.radians(35.)*around
    pitch=pitch*(1-around)+np.radians(-54.)*around
    # Join the loop at the boarding door without turning into the door skin.
    start=blend((2.26-distance)/1.42)
    az=az*(1-start)+np.radians(71.)*start
    turn=blend((distance-cuts[-1]+3.15)/2.82)
    az=az*(1-turn)+np.radians(-289.)*turn
    az=gaussian_filter1d(az,31,mode='nearest')
    pitch=gaussian_filter1d(pitch,33,mode='nearest')
    # Constant stride along the aisles, with longer beats at curves and
    # stairways. Make a continuously differentiable stop at both ends.
    speed=np.where((segment==1)|(segment==3),.79,1.215)
    speed=np.minimum(speed,.804+np.maximum(0,(np.abs(path[:,0]-6.74)-.25))*.352)
    speed=np.minimum(speed,1.02/(np.abs(np.gradient(az,distance))+.01))
    speed=np.minimum(speed,np.maximum(.23,np.sqrt(np.minimum(distance,u[-1]-distance)*1.416)))
    speed=gaussian_filter1d(speed,44,mode='nearest')
    time=np.r_[0,np.cumsum(np.diff(distance)*2/(speed[1:]+speed[:-1]))]
    length=math.ceil((time[-1]+1.5)*24)
    q=np.arange(length)/24-.75
    pose=interpolate(time,np.column_stack([path,az,pitch]),q)
    seg=np.interp(q,time,segment).round().astype(int)
    for j in [0,2,4]:
        assert walkable[int(j==2)][ix(pose[seg==j])].all()
    key=np.r_[True,np.diff(seg)!=0]
    print('Frame starts',np.nonzero(key)[0]+1,'count',length,'duration',length/24)
    print('Angular speeds • yaw, tilt',np.max(np.abs(np.diff(np.degrees(pose[:,3:]),axis=0)),axis=0)*24)
    result=dict(fps=24,positions=np.round(pose,6).tolist(),sections=seg.tolist())
    Path('build/walk_path.json').write_text(json.dumps(result,separators=(',',':'),allow_nan=False))
if __name__=='__main__':route()
