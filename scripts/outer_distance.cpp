// Distance to polygon interiors on the flight and ground configurations.
// Narrow-band exact distances are extended when the sparse texture is packed.
#include <simd/simd.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cstdint>
#include <algorithm>
#include <vector>
#include <cassert>
#include <string>
#include <chrono>
using V=simd_float3;
using I=simd_int3;
using U=uint32_t;
struct Vertex {float x,y,z;U paint;V p()const{return V{x,y,z};}};
struct Face {U a,b,c;};
struct Site {float x,y,z;U paint;float u,v,w;U index;};
static_assert(sizeof(Site)==32);
static auto now=std::chrono::steady_clock::now();
static double elapsed(){return std::chrono::duration<double>(std::chrono::steady_clock::now()-now).count();}
template<class T>std::vector<T> load(std::string file){
    FILE*f=fopen(file.c_str(),"rb");assert(f);
    fseek(f,0,SEEK_END);
    size_t bytes=ftell(f);assert(!(bytes%sizeof(T)));rewind(f);
    std::vector<T> a(bytes/sizeof(T));
    assert(fread(a.data(),sizeof(T),a.size(),f)==a.size());fclose(f);return a;
}
static constexpr float band=1.28f;
static I cells;
static V origin;
static float step;
static std::vector<float> distance2;
static std::vector<U> nearest;
static inline V segment(V p,V a,V b){
    V t=b-a;
    return a+t*simd_clamp(simd_dot(p-a,t)/std::max(1.e-15f,simd_length_squared(t)),0.f,1.f);
}
static inline V closest(V p,V a,V b,V c,V n){
    V q=p-n*simd_dot(n,p-a);
    if(simd_dot(simd_cross(b-a,q-a),n)>=0&&simd_dot(simd_cross(c-b,q-b),n)>=0&&simd_dot(simd_cross(a-c,q-c),n)>=0)return q;
    V x=segment(p,a,b),y=segment(p,b,c),z=segment(p,c,a);
    V t=simd_distance_squared(x,p)<simd_distance_squared(y,p)?x:y;
    return simd_distance_squared(t,p)<simd_distance_squared(z,p)?t:z;
}
static void raster(U k,V a,V b,V c,V n){
    // Break up very long diagonal triangles to avoid scanning their volume.
    V lo=simd_min(a,simd_min(b,c));
    V hi=simd_max(a,simd_max(b,c));
    float l=simd_reduce_max(hi-lo);
    if(l>16.f){
        float e=simd_distance_squared(a,b),f=simd_distance_squared(b,c),g=simd_distance_squared(c,a);
        if(f>=e&&f>=g)std::swap(a,c);
        else if(g>=e&&g>=f)std::swap(b,c);
        V h=(a+b)*.5f;
        V t=simd_cross(b-a,c-a);
        V m=simd_dot(t,n)<0.f?-n:n;
        raster(k,a,h,c,m);raster(k,h,b,c,m);return;
    }
    I low=simd_max(I{0,0,0},simd_int(simd::ceil(lo-band)));
    I high=simd_min(cells-1,simd_int(simd::floor(hi+band)));
    for(int z=low.z;z<=high.z;z++)for(int y=low.y;y<=high.y;y++){
        U row=(z*cells.y+y)*cells.x;
        for(int x=low.x;x<=high.x;x++){
            U id=row+x;V p=V{float(x),float(y),float(z)};
            float old=distance2[id];
            float dot=simd_dot(n,p-a);
            if(dot*dot>=old)continue;
            V q=closest(p,a,b,c,n);
            float d=simd_distance_squared(q,p);
            if(d<old){distance2[id]=d;nearest[id]=k;}
        }
    }
}
int main(int argc,char**argv){
    assert(argc==4);
    setbuf(stdout,nullptr);
    auto params=load<float>(argv[1]);assert(params.size()==7);
    step=params[0];cells=simd_int(V{params[1],params[2],params[3]});
    origin=V{params[4],params[5],params[6]};
    auto vertices=load<Vertex>(std::string(argv[2])+".geo");
    auto faces=load<Face>(std::string(argv[2])+".idx");
    U count=cells.x*cells.y*cells.z;
    distance2.assign(count,band*band);nearest.assign(count,~0u);
    for(auto&v:vertices){
        V p=(v.p()-origin)/step;
        assert(simd_reduce_min(p)>1&&simd_reduce_min(simd_float(cells)-p)>1);
        v.x=p.x;v.y=p.y;v.z=p.z;
    }
    for(U k=0;k<faces.size();k++){
        auto t=faces[k];V a=vertices[t.a].p(),b=vertices[t.b].p(),c=vertices[t.c].p();
        V n=simd_cross(b-a,c-a);
        if(simd_length_squared(n)<1.e-15f)continue;
        raster(k,a,b,c,simd_normalize(n));
    }
    printf("%.2fs  %lu triangles sampled in %.1f million cells\n",elapsed(),faces.size(),count*1.e-6);
    FILE* out=fopen(argv[3],"wb");assert(out);
    U contacts=0;
    for(U id=0;id<count;id++)if(nearest[id]!=~0u){
        auto t=faces[nearest[id]];
        V a=vertices[t.a].p(),b=vertices[t.b].p(),c=vertices[t.c].p();
        V n=simd_normalize(simd_cross(b-a,c-a));
        V p={float(id%cells.x),float((id/cells.x)%cells.y),float(id/(cells.x*cells.y))};
        V q=closest(p,a,b,c,n);
        if(simd_dot(n,p-q)<0.f)n=-n;
        V pos=origin+q*step;
        Site s{pos.x,pos.y,pos.z,vertices[t.a].paint,n.x,n.y,n.z,id};
        assert(fwrite(&s,sizeof(s),1,out)==1);contacts++;
    }
    fclose(out);printf("%.2fs  %u narrow-band intersections\n",elapsed(),contacts);
}
