// Scan the installed triangles along the three world axes. Keep air-facing
// surface samples, including opposite sides of thin trays and overhead doors.
// The result is independent of every camera and of the HDR illumination.
#ifdef __APPLE__
#include <simd/simd.h>
using V=simd_float3;
using I=simd_int3;
static inline I integers(V a){return simd_int(a);}
static inline bool outside(I a,I b){return simd_any(a<0)||simd_any(a>=b);}
static inline V low(V a,V b){return simd_min(a,b);}
static inline V high(V a,V b){return simd_max(a,b);}
static inline V clampUnit(V a){return simd_clamp(a,-1.f,1.f);}
static inline V crossProduct(V a,V b){return simd_cross(a,b);}
static inline float lengthSquared(V a){return simd_length_squared(a);}
static inline float maxComponent(V a){return simd_reduce_max(simd_abs(a));}
static inline V normalized(V a){return simd_normalize(a);}
#else
#include "rt/triple.hpp"
#endif
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cmath>
#include <vector>
#include <cstdint>
#include <array>
#include <cstdlib>
#include <string>
#include <limits>
#include <chrono>
using U=uint32_t;
static V start={0,-3.60f,2.f};
static V span={60,7.20f,9};
static float rate=40;
static I dims;
static U planeBase[3];
static auto launch=std::chrono::steady_clock::now();
static double secs(){return std::chrono::duration<double>(std::chrono::steady_clock::now()-launch).count();}
struct Vertex{float x,y,z;U material;float u,v; V pos()const{return V{x,y,z};}};
struct Face{U a,b,c;};
struct Material{float data[16];};
struct Sample{U column; float depth; U normal; U primitive;};
struct Site{float x,y,z,label,nx,ny,nz,clearance;};
static_assert(sizeof(Vertex)==24&&sizeof(Face)==12&&sizeof(Site)==32);
static void check(bool b,const char* why){if(!b){fprintf(stderr,"Surface export: %s\n",why);exit(1);}}
template<class T> static void read(FILE*f,T*ptr,size_t n=1){check(fread(ptr,sizeof(T),n,f)==n,"file read");}
template<class T> static T get(FILE*f){T t; read(f,&t);return t;}
static U pack(V p){
  I n=integers(clampUnit(p)*511.f+512.5f);
  return n[0]|(n[1]<<10)|(n[2]<<20);
}
static V unit(U k){return normalized(V{float(k&1023u)-512.f,float((k>>10)&1023u)-512.f,float(k>>20)-512.f});}
struct Space{
  I size;
  V origin;
  float step;
  std::vector<uint8_t> confidence;
  void load(const char*file){
    FILE*f=fopen(file,"rb");check(f,"open space");
    for(int i=0;i<3;i++)size[i]=get<int>(f);
    for(int i=0;i<3;i++)origin[i]=get<float>(f);
    step=get<float>(f);
    confidence.resize(size[0]*size[1]*size[2]);
    read(f,confidence.data(),confidence.size());
    fclose(f);
  }
  bool clear(V p)const{
    const I i=integers((p-origin)/step+.5f);
    if(outside(i,size))return false;
    return confidence[i.x+size.x*(i.y+size.y*i.z)]>25;
  }
};
static std::vector<Sample> samples;
static inline void raster(V p,V q,V s,U primitive=0){
  V norm=crossProduct(q-p,s-p);
  if(lengthSquared(norm)<1.e-18f)return;
  norm=normalized(norm);
  float limit=maxComponent(norm)*.936f;
  V a=(p-start)*rate-.5f,b=(q-start)*rate-.5f,c=(s-start)*rate-.5f;
  V lo=low(a,low(b,c));
  V hi=high(a,high(b,c));
  U direction=pack(norm);
  for(int d=0;d<3;d++){
    if(std::abs(norm[d])<limit)continue;
    int x=(d+1)%3,y=(d+2)%3;
    int l=std::max(0,int(ceilf(lo[x]))),r=std::min(dims[x]-1,int(floorf(hi[x])));
    int bottom=std::max(0,int(ceilf(lo[y]))),top=std::min(dims[y]-1,int(floorf(hi[y])));
    if(l>r||bottom>top)continue;
    float ux=b[x]-a[x],uy=b[y]-a[y],vx=c[x]-a[x],vy=c[y]-a[y];
    float det=ux*vy-uy*vx;
    if(fabsf(det)<1.e-12f)continue;
    float dx=vy/det,dy=-uy/det,fx=-vx/det,fy=ux/det;
    for(int j=bottom;j<=top;j++){
      float base=(j-a[y])*fx,second=(j-a[y])*fy;
      for(int i=l;i<=r;i++){
        float u=base+(i-a[x])*dx,v=second+(i-a[x])*dy;
        if(std::min(u,v)<-.00001f||u+v>1.00001f)continue;
        float depth=p[d]+u*(q[d]-p[d])+v*(s[d]-p[d]);
        if(depth<start[d]||depth>start[d]+span[d])continue;
        samples.push_back({planeBase[d]+U(i+j*dims[x]),depth,direction,primitive});
      }
    }
  }
}
int main(int argc,char**argv){
  check(argc>=5,"geometry space output step-rate");
  rate=std::stof(argv[4]);
  const bool study=argc>=12&&std::string(argv[5])=="--box";
  check(rate>=10&&rate<=(study?500:72),"rate out of bounds");
  const bool indexed=study&&argc>=13&&std::string(argv[12])=="--indexed";
  const bool shell=argc>=6&&std::string(argv[5])=="--shell";
  if(shell){
    start=V{-2,-42,-1};
    span=V{77,84,28};
    check(rate<=38,"surface grid must be representable in float32");
  }
  if(study){
    for(int j=0;j<3;j++){
      start[j]=std::stof(argv[6+j]);
      span[j]=std::stoi(argv[9+j])/rate;
      check(span[j]>0.f,"empty study");
    }
  }
  dims=integers(span*rate+.5f);
  check(double(dims.x)*dims.y+double(dims.y)*dims.z+double(dims.z)*dims.x<16777216.,"inexact sample labels");
  planeBase[0]=0;
  planeBase[1]=dims.y*dims.z;
  planeBase[2]=planeBase[1]+dims.z*dims.x;
  Space space;
  size_t sampledFaces=0;
  if(shell){
    struct HullVertex{float x,y,z;U albedo;V pos()const{return V{x,y,z};}};
    auto load=[]<class T>(const char* path,std::vector<T>& data){
      FILE* f=fopen(path,"rb");check(f,"open exterior stream");
      fseek(f,0,SEEK_END);
      size_t size=ftell(f);rewind(f);
      check(size>0&&size%sizeof(T)==0,"exterior stride");
      data.resize(size/sizeof(T));read(f,data.data(),data.size());fclose(f);
    };
    std::vector<HullVertex> vertices;
    std::vector<Face> faces;
    load(argv[1],vertices);load(argv[2],faces);
    samples.reserve(size_t(rate*rate*12500));
    for(auto const& t:faces)raster(vertices[t.a].pos(),vertices[t.b].pos(),vertices[t.c].pos());
    sampledFaces=faces.size();
  }else{
    if(!study)space.load(argv[2]);
    FILE* f=fopen(argv[1],"rb");check(f,"open geometry");
    U n=get<U>(f),t=get<U>(f),c=get<U>(f),m=get<U>(f);
    check(n>0&&t>0&&c>0&&m>0,"empty stream");
    std::vector<Material> mats(m);
    fseek(f,-long(m*sizeof(Material)),SEEK_END);
    read(f,mats.data(),m);fseek(f,16,SEEK_SET);
    samples.reserve(size_t(rate*rate*(study?80:17200)));
    std::vector<Vertex> vertices;
    std::vector<Face> faces;
    U offset=0;
    for(U i=0;i<c;i++){
      auto nv=get<U>(f),ni=get<U>(f);
      vertices.resize(nv);faces.resize(ni/3);
      read(f,vertices.data(),nv);read(f,faces.data(),ni/3);
      for(auto const&face:faces){
        auto const&a=vertices[face.a-offset];
        const auto& mat=mats[a.material].data;
        if(mat[15]<.5f||mat[14]>.0f||(mat[4]+mat[5]+mat[6]>4&&mat[8]+mat[9]+mat[10]>4))continue;
        raster(a.pos(),vertices[face.b-offset].pos(),vertices[face.c-offset].pos(),i);
      }
      offset+=nv;
    }
    fclose(f);
    sampledFaces=t;
  }
  printf("%.2fs  %lu projections from %lu faces\n",secs(),samples.size(),sampledFaces);fflush(stdout);
  std::sort(samples.begin(),samples.end(),[](Sample a,Sample b){
    return a.column!=b.column?a.column<b.column:a.depth<b.depth;
  });
  FILE*g=fopen(argv[3],"wb");check(g,"open output");
  int stored=0;int scanned=0;
  for(size_t base=0;base<samples.size();){
    U family=samples[base].column;
    int d=family>=planeBase[2]?2:family>=planeBase[1]?1:0;
    int x=(d+1)%3,y=(d+2)%3;
    V pos=start;
    pos[x]+=(.5f+float((family-planeBase[d])%dims[x]))/rate;
    pos[y]+=(.5f+float((family-planeBase[d])/dims[x]))/rate;
    size_t last=base;
    while(last<samples.size()&&samples[last].column==family)last++;
    for(size_t j=base;j<last;j++){
      auto const&hit=samples[j];
      pos[d]=hit.depth;
      V face=unit(hit.normal);
      for(int sign:{-1,1}){
        float gap=1.f;
        if(sign<0&&j>base)gap=pos[d]-samples[j-1].depth;
        if(sign>0&&j+1<last)gap=samples[j+1].depth-pos[d];
        if(gap<(study?.002f:shell?.006f:.012f))continue;
        ++scanned;
        V normal=face*(sign*(face[d]>0.f?1.f:-1.f));
        if(!study&&!shell&&!space.clear(pos+normal*std::min(.064f,.45f*gap)))continue;
        V p=shell?pos:pos+normal*(study?.00044f:.00084f);
        Site site{p.x,p.y,p.z,float(family),normal.x,normal.y,normal.z,indexed?float(hit.primitive):std::min(1.f,gap)};
        check(fwrite(&site,sizeof(site),1,g)==1,"write output");stored++;
      }
    }
    base=last;
  }
  fclose(g);
  printf("%.2fs  retained %d of %d surface normals\n",secs(),stored,scanned);
}
