// Intersect the actual scene 01 triangles with parallel YZ planes. Every segment
// keeps its source object. Coordinates use the front elevation convention (-Y,Z).
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>
#include <cstring>

namespace {
struct Pt { double x, y, z; };
struct Segment { int32_t id, u0, v0, u1, v1; };
static_assert(sizeof(Segment) == 20);
struct Plane {
    double x;
    double reach=0, lo=1e9, hi=-1e9;
    std::vector<Segment> lines;
    void see(double y, double z) {
        reach=std::max(reach,std::abs(y));
        lo=std::min(lo,z);
        hi=std::max(hi,z);
    }
};
std::vector<Plane> planes;
std::vector<double> stations;
std::vector<Pt> transformed;
double depth;
inline int toUnit(double a) { return std::lround(100000.*a); }
inline Pt mix(const Pt &a, const Pt &b, double x) {
    double t=(x-a.x)/(b.x-a.x);
    return {x, a.y+(b.y-a.y)*t,a.z+(b.z-a.z)*t};
}
inline void intersect(const Pt* t, double x, Plane &p, int id) {
    // Half-open rule at shared vertices. Coplanar faces acquire their outer
    // edges through the non-coplanar triangles alongside them.
    Pt a[2];
    int n=0;
    for(int k=0;k<3;++k) {
        const Pt& u=t[k];
        const Pt& v=t[(k+1)%3];
        if((u.x<=x)!=(v.x<=x)) {
            a[n++]=mix(u,v,x);
        }
    }
    if(n!=2) return;
    p.see(a[0].y,a[0].z);
    p.see(a[1].y,a[1].z);
    if(id<0) return;
    Segment s{id,toUnit(-a[0].y),toUnit(a[0].z),toUnit(-a[1].y),toUnit(a[1].z)};
    if(s.u0!=s.u1 || s.v0!=s.v1)p.lines.push_back(s);
}
}

extern "C" void begin_sections(double *start, int n, double aft) {
    stations.assign(start,start+n);
    planes.clear();
    for(double x:stations)planes.push_back(Plane{x});
    depth=aft;
}

extern "C" void add_faces(const float *v,int m,const double *matrix,const uint32_t *indices,int n,int id) {
    transformed.resize(m);
    for(int i=0;i<m;++i) {
        const float *a=v+3*i;
        auto at=[&](int row){
            const double *b=matrix+4*row;
            return b[0]*a[0]+b[1]*a[1]+b[2]*a[2]+b[3];
        };
        Pt vtx{at(0),at(1),at(2)};
        transformed[i]=vtx;
        // The silhouette bounds of each slab must include vertices inside,
        // along with the edges crossing either boundary of the slab.
        auto from=std::lower_bound(stations.begin(),stations.end(),vtx.x-depth)-stations.begin();
        for(size_t j=from;j<stations.size() && stations[j]<=vtx.x;++j)planes[j].see(vtx.y,vtx.z);
    }
    for(int i=0;i<n;i+=3) {
        Pt tri[3]{transformed[indices[i]],transformed[indices[i+1]],transformed[indices[i+2]]};
        double x0=std::min({tri[0].x,tri[1].x,tri[2].x});
        double x1=std::max({tri[0].x,tri[1].x,tri[2].x});
        if(x0==x1)continue;
        for(int side=0;side<2;++side) {
            double q=side?depth:0;
            auto next=std::lower_bound(stations.begin(),stations.end(),x0-q)-stations.begin();
            for(size_t j=next;j<stations.size() && stations[j]+q<x1;++j)
                intersect(tri,stations[j]+q,planes[j],side?-1:id);
        }
    }
}
extern "C" int segments(int i,double *size) {
    Plane &p=planes[i];
    size[0]=p.reach;size[1]=p.lo;size[2]=p.hi;
    return int(p.lines.size());
}
extern "C" void copy_lines(int i,Segment *to) {
    Plane &p=planes[i];
    if(!p.lines.empty())std::memcpy(to,p.lines.data(),p.lines.size()*sizeof(Segment));
}
