// Diffuse irradiance cache for a moving eye. Metres in the parked cabin.
// Physical lamp positions come from the saved overnight model. Surfaces are
// voxelised at twice the irradiance resolution and used only to occlude probes.
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <cstdio>
using std::max;
using std::min;
struct V {
    float x,y,z;
    V operator+(V v)const{return {x+v.x,y+v.y,z+v.z};}
    V operator-(V v)const{return {x-v.x,y-v.y,z-v.z};}
    V operator*(float v)const{return {x*v,y*v,z*v};}
    float dot(V v)const{return x*v.x+y*v.y+z*v.z;}
    V cross(V v)const{return {y*v.z-z*v.y,z*v.x-x*v.z,x*v.y-y*v.x};}
    float len2()const{return dot(*this);}
    float len()const{return sqrtf(len2());}
};
constexpr int X=720,Y=90,Z=75;
constexpr float res=.08f,ires=2/res;
constexpr V origin={-.2f,-3.6f,4.8f};
constexpr int w=X*2,h=Y*2,d=Z*2;
static uint8_t mask[w*h*d];
inline V sample(V world){return (world-origin)*ires;}
inline int coord(V v){
    if(v.x<0||v.x>=w||v.y<0||v.y>=h||v.z<0||v.z>=d)return -1;
    return int(v.x)+(int(v.y)+h*int(v.z))*w;
}
inline void mark(V v){int p=coord(v);if(p>=0)mask[p]=1;}
inline bool full(V v){int p=coord(v);return p>=0&&mask[p];}
inline float smooth(float u){u=max(0.f,min(u,1.f));return u*u*(3.f-2.f*u);}
extern "C" void voxelize(const V* p,const uint32_t* ids,int count){
    for(int k=0;k<count;k+=3){
        V a=sample(p[ids[k]]),b=sample(p[ids[k+1]]),c=sample(p[ids[k+2]]);
        if(max(a.z,max(b.z,c.z))<0.f||min(a.z,min(b.z,c.z))>=d)continue;
        float ab=(b-a).len2(),bc=(c-b).len2(),ca=(a-c).len2();
        if(ab<.25f&&ca<.25f){mark(a);mark(b);mark(c);continue;}
        if(bc>ab&&bc>ca)std::swap(a,c);
        else if(ca>ab)std::swap(c,b);
        V u=b-a,v=c-a;
        float len=max(u.len(),.00001f);
        int n=max(1,int(ceilf(v.cross(u).len()*1.75f/len)));
        // Sample along the longest side and then the altitude. This
        // avoids quadratic work for long thin strips in the headliners.
        for(int i=0;i<n;++i){
            float j=float(i)/n;
            int m=max(1,int(ceilf((1-j)*len*1.7f)));
            V from=a+v*j,step=u*((1-j)/m);
            for(int t=0;t<=m;t++)mark(from+step*t);
        }
        mark(c);
    }
}
inline float trace(V a,V b,float length,int type){
    V u=sample(a),v=sample(b);
    int parts=max(1,int(length*ires*1.41f));
    V step=(v-u)*(1.f/parts);
    // Area emitter points may sit inside a moulded diffuser. Bias from
    // both ends, because the receiver samples are points in the air.
    int first=type==1?3:type==3?5:4;
    for(int i=first;i<parts-1;i++){
        if(full(u+step*i))return .036f;
    }
    return 1.f;
}
struct Record{V rgb,dir;float intensity;};
extern "C" void occupied(uint8_t* result){
    for(int z=0;z<Z;z++)for(int y=0;y<Y;y++)for(int x=0;x<X;x++){
        int n=0;
        for(int dz=0;dz<2;dz++)for(int dy=0;dy<2;dy++)for(int dx=0;dx<2;dx++)
            n+=mask[2*x+dx+w*(2*y+dy+h*(2*z+dz))];
        result[(z*Y+y)*X+x]=n;
    }
}
extern "C" void illum(Record* result,const float* info,int type){
    V p={info[0],info[1],info[2]},axis={info[3],info[4],info[5]},flux={info[6],info[7],info[8]};
    float r=info[9],dist=info[10],outer=info[11],inner=info[12];
    V delta=(p-origin)*(1.f/res);
    int reach=int(ceilf(dist/res));
    int x0=max(0,int(delta.x)-reach),x1=min(X,int(delta.x)+reach+1);
    int y0=max(0,int(delta.y)-reach),y1=min(Y,int(delta.y)+reach+1);
    int z0=max(0,int(delta.z)-reach),z1=min(Z,int(delta.z)+reach+1);
    for(int z=z0;z<z1;++z)for(int y=y0;y<y1;++y)for(int x=x0;x<x1;++x){
        V q=origin+V{x+.5f,y+.5f,z+.5f}*res;
        V a=q-p;
        float rr=a.len2();
        if(rr>=dist*dist||rr<1e-8f)continue;
        float l=sqrtf(rr);
        V u=a*(1.f/l);
        float cosine=u.dot(axis);
        float k=type==0?1.f:type==1?smooth((cosine-outer)/(inner-outer)):max(0.f,cosine);
        if(k<=0)continue;
        float profile=smooth((dist-l)/(.34f*dist));
        k*=trace(p,q,l,type)*profile/(rr+r*r);
        V rgb=flux*k;
        float Yl=.219f*rgb.x+.681f*rgb.y+.10f*rgb.z;
        Record&v=result[(z*Y+y)*X+x];
        v.rgb=v.rgb+rgb;
        v.dir=v.dir-u*Yl;
        v.intensity+=Yl;
    }
}
