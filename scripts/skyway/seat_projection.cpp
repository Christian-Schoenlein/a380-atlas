// Orthographic object pass through the same depth interval as the Cycles
// section camera. Real cut vectors remain a separate, zero-depth measurement.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace {
struct Vertex {float u, v, d;};
struct Face {Vertex a,b,c; uint16_t id;};
struct Slice {
  float near;
  std::vector<uint32_t> faces;
};
std::vector<Slice> slices;
std::vector<Face> scene;
std::vector<Vertex> world;
std::vector<float> z;
float depth;
int ppm,w,h;

void draw(const Face& tri, float visible, uint16_t *ids) {
    auto &[a,b,c,seat] = tri;
    float x=b.u-a.u,y=b.v-a.v,i=c.u-a.u,j=c.v-a.v;
    float det=x*j-i*y;
    if (std::abs(det)<1.e-7f) return;
    float near=visible, far=visible+depth;
    int x0=std::max(0,(int)std::ceil(std::min({a.u,b.u,c.u})));
    int x1=std::min(w-1,(int)std::floor(std::max({a.u,b.u,c.u})));
    int y0=std::max(0,(int)std::ceil(std::min({a.v,b.v,c.v})));
    int y1=std::min(h-1,(int)std::floor(std::max({a.v,b.v,c.v})));
    if (x1<x0||y1<y0) return;
    float one=1.f/det;
    x*=one;y*=one;i*=one;j*=one;
    float d1=b.d-a.d,d2=c.d-a.d;
    for(int v=y0;v<=y1;++v){
        float row=v-a.v;
        for(int u=x0;u<=x1;++u){
            float s=(u-a.u)*j-row*i;
            if(s<-.00001f||s>1.00001f)continue;
            float t=row*x-(u-a.u)*y;
            if(t<-.00001f||s+t>1.00001f)continue;
            float d=a.d+s*d1+t*d2;
            auto p=v*w+u;
            if(d<near||d>far||d>z[p])continue;
            z[p]=d;
            ids[p]=seat;
        }
    }
}
}
extern "C" void start(const double *mm,int count,int scale,float distance){
    ppm=scale;w=7*ppm;h=6*ppm;
    z.resize(w*h);
    depth=distance;
    for(int i=0;i<count;i++)slices.push_back({float(mm[i]*.001),{}});
}
extern "C" void add(const float *position,int count,const double *m,const uint32_t *faces,int n,uint16_t seat) {
    world.resize(count);
    for(int k=0;k<count;k++){
        auto p=position+k*3;
        auto at=[&](int i){return p[0]*m[i]+p[1]*m[i+1]+p[2]*m[i+2]+m[i+3];};
        world[k]={float((3.5-at(4))*ppm-.5),float((10.5-at(8))*ppm-.5),float(at(0))};
    }
    for(int k=0;k<n;k+=3){
        auto a=world[faces[k]],b=world[faces[k+1]],c=world[faces[k+2]];
        if(std::max({a.u,b.u,c.u})<0||std::min({a.u,b.u,c.u})>=w||
           std::max({a.v,b.v,c.v})<0||std::min({a.v,b.v,c.v})>=h) continue;
        float lo=std::min({a.d,b.d,c.d})-depth,hi=std::max({a.d,b.d,c.d});
        auto it=std::lower_bound(slices.begin(),slices.end(),lo,[](const Slice &s,float o){return s.near<o;});
        if(it==slices.end()||it->near>hi)continue;
        uint32_t index=scene.size();
        scene.push_back({a,b,c,seat});
        for(;it!=slices.end()&&it->near<=hi;++it)it->faces.push_back(index);
    }
}
extern "C" void render(int index,uint16_t *ids){
    std::fill(z.begin(),z.end(),1.e8f);
    const auto &s=slices[index];
    for(auto offset:s.faces)draw(scene[offset],s.near,ids);
}
