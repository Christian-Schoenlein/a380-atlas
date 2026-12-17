// Ray bundles against many meshes. Build a small tree over finite segments,
// then walk it with each triangle. No scene-size memory overhead.
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <vector>
struct Point {
    float x,y,z;
    float at(int i)const{return i==0?x:i==1?y:z;}
    Point operator-(Point b)const{return {x-b.x,y-b.y,z-b.z};}
    Point operator+(Point b)const{return {x+b.x,y+b.y,z+b.z};}
    Point cross(Point b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    float dot(Point b)const{return x*b.x+y*b.y+z*b.z;}
};
static Point low(Point a,Point b){return {std::min(a.x,b.x),std::min(a.y,b.y),std::min(a.z,b.z)};}
static Point high(Point a,Point b){return {std::max(a.x,b.x),std::max(a.y,b.y),std::max(a.z,b.z)};}
struct Ray{Point a,d,mid,lo,hi; int id;};
struct Node{
    Point lo,hi;
    int a,b,left=-1,right=-1;
    bool misses(Point p,Point q)const{
        return p.x>hi.x||p.y>hi.y||p.z>hi.z||q.x<lo.x||q.y<lo.y||q.z<lo.z;
    }
};
static std::vector<Ray> rays;
static std::vector<Node> nodes;
static float* nearHit;
static int* hit;
static int split(int a,int b){
    int n=int(nodes.size());
    nodes.push_back({rays[a].lo,rays[a].hi,a,b});
    Point p=rays[a].mid,q=p;
    for(int i=a+1;i<b;++i){
        auto &r=rays[i];
        nodes[n].lo=low(nodes[n].lo,r.lo);
        nodes[n].hi=high(nodes[n].hi,r.hi);
        p=low(p,r.mid);q=high(q,r.mid);
    }
    if(b-a>8){
        Point w=q-p;
        int k=w.x>w.y?0:1;
        if(w.z>w.at(k))k=2;
        int m=(a+b)/2;
        std::nth_element(rays.begin()+a,rays.begin()+m,rays.begin()+b,
            [k](const Ray&x,const Ray&y){return x.mid.at(k)<y.mid.at(k);});
        int l=split(a,m),r=split(m,b);
        nodes[n].left=l;nodes[n].right=r;
    }
    return n;
}
extern "C" void setup(const Point* pairs,int n,float* frac,int* index){
    rays.clear();nodes.clear();nearHit=frac;hit=index;
    for(int i=0;i<n;++i){
        auto p=pairs[i*2],q=pairs[i*2+1];
        rays.push_back({p,q-p,p+q,low(p,q),high(p,q),i});
        nearHit[i]=1;hit[i]=-1;
    }
    if(n)split(0,n);
}
static void walk(const Node&v,Point p,Point q,Point a,Point u,Point w,int id){
    if(v.misses(p,q))return;
    if(v.left>=0){
        walk(nodes[v.left],p,q,a,u,w,id);
        walk(nodes[v.right],p,q,a,u,w,id);
        return;
    }
    for(int i=v.a;i<v.b;++i){
        auto &r=rays[i];
        if(p.x>r.hi.x||p.y>r.hi.y||p.z>r.hi.z||q.x<r.lo.x||q.y<r.lo.y||q.z<r.lo.z)continue;
        Point c=r.d.cross(w);
        float det=u.dot(c);
        if(std::abs(det)<1.e-11f)continue;
        auto t=r.a-a;
        float x=t.dot(c)/det;
        if(x<0||x>1)continue;
        auto e=t.cross(u);
        float y=r.d.dot(e)/det;
        if(y<0||x+y>1)continue;
        float f=w.dot(e)/det;
        if(f>.00001f&&f<nearHit[r.id]){nearHit[r.id]=f;hit[r.id]=id;}
    }
}
extern "C" void test_mesh(const Point* pts,const uint32_t* t,int n,int id){
    for(int j=0;j<n;j+=3){
        Point a=pts[t[j]],b=pts[t[j+1]],c=pts[t[j+2]];
        walk(nodes[0],low(low(a,b),c),high(high(a,b),c),a,b-a,c-a,id);
    }
}
