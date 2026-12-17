// Ambient visibility in two configurations for the offline tabletop aircraft.
// Distances use aircraft metres. Each hemisphere is sampled once, testing
// both the local assembly and nearby surfaces in the closed airframe.
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <vector>
#include <thread>
#include <atomic>
struct V {
    float x,y,z;
    float operator[](int i)const{return i==0?x:i==1?y:z;}
    V operator+(V a)const{return {x+a.x,y+a.y,z+a.z};}
    V operator-(V a)const{return {x-a.x,y-a.y,z-a.z};}
    V operator*(float f)const{return {x*f,y*f,z*f};}
};
inline V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V unit(V x){return x*(1.f/std::sqrt(std::max(dot(x,x),1e-16f)));}
inline V vmin(V x,V y){return {std::min(x.x,y.x),std::min(x.y,y.y),std::min(x.z,y.z)};}
inline V vmax(V x,V y){return {std::max(x.x,y.x),std::max(x.y,y.y),std::max(x.z,y.z)};}
struct Bounds {
    V lo{1e9f,1e9f,1e9f},hi{-1e9f,-1e9f,-1e9f};
    void add(V a){lo=vmin(lo,a);hi=vmax(hi,a);}
    void add(Bounds a){lo=vmin(lo,a.lo);hi=vmax(hi,a.hi);}
    float area()const{V d=hi-lo;return d.x*d.y+d.x*d.z+d.y*d.z;}
};
struct Face {V a,e1,e2,c;int group;};
struct Node {Bounds box;int l=0,r=0,axis=0;uint64_t groups=0;};
inline float reciprocal(float x){return 1.f/(std::abs(x)<1e-16f?1e-16f:x);}
struct Ray {
    V o,d,inv;
    Ray(V p,V q):o(p),d(q),inv({reciprocal(q.x),reciprocal(q.y),reciprocal(q.z)}){}
    bool hits(const Bounds& b,float hi)const{
        float low=0;
        for(int i=0;i<3;i++){
            float v=inv[i],a=(b.lo[i]-o[i])*v,c=(b.hi[i]-o[i])*v;
            low=std::max(low,std::min(a,c));hi=std::min(hi,std::max(a,c));
        }
        return hi>=low;
    }
    float hit(const Face& f)const{
        V h=cross(d,f.e2);float det=dot(f.e1,h);
        if(std::abs(det)<1.e-14f)return 1000.f;
        V s=o-f.a;
        float u=dot(s,h)/det;
        if(u<0.f||u>1.f)return 1000.f;
        V q=cross(s,f.e1);float v=dot(d,q)/det;
        if(v<0.f||u+v>1.f)return 1000.f;
        float t=dot(f.e2,q)/det;
        return t>.0006f?t:1000.f;
    }
};
class Scene{
public:
    std::vector<Face> faces;
    std::vector<Node> nodes;
    struct Bin{Bounds b;int count=0;};
    int build(int begin,int end,int level=0){
        Node n;Bounds centres;
        for(int i=begin;i<end;i++){
            const Face& t=faces[i];
            n.box.add(t.a);n.box.add(t.a+t.e1);n.box.add(t.a+t.e2);
            n.groups|=uint64_t(1)<<t.group;centres.add(t.c);
        }
        int id=(int)nodes.size();
        nodes.push_back(n);
        int size=end-begin;
        if(size<=5||level>48){nodes[id].l=-begin-1;nodes[id].r=end;return id;}
        constexpr int N=10;
        float best=1.e30f;int axis=-1,split=0;
        auto bucket=[&](const Face& f,int j){
            return std::clamp(int((f.c[j]-centres.lo[j])*N/(centres.hi[j]-centres.lo[j])),0,N-1);
        };
        for(int j=0;j<3;j++){
            if(centres.hi[j]-centres.lo[j]<1.e-6f)continue;
            Bin bins[N];float cost[N];Bounds ext;int count=0;
            for(int i=begin;i<end;i++){
                const auto& t=faces[i];auto& u=bins[bucket(t,j)];
                ++u.count;u.b.add(t.a);u.b.add(t.a+t.e1);u.b.add(t.a+t.e2);
            }
            for(int k=0;k<N;k++){
                if(bins[k].count){count+=bins[k].count;ext.add(bins[k].b);}
                cost[k]=count?ext.area()*count:1.e30f;
            }
            ext=Bounds();count=0;
            for(int k=N-1;k>=1;k--){
                if(bins[k].count){count+=bins[k].count;ext.add(bins[k].b);}
                float w=cost[k-1]+(count?ext.area()*count:1.e30f);
                if(w<best){best=w;axis=j;split=k;}
            }
        }
        if(axis<0){nodes[id].l=-begin-1;nodes[id].r=end;return id;}
        int mid=int(std::partition(faces.begin()+begin,faces.begin()+end,[&](const Face& f){
            return bucket(f,axis)<split;
        })-faces.begin());
        if(mid<=begin||mid>=end)mid=begin+size/2;
        int left=build(begin,mid,level+1),right=build(mid,end,level+1);
        nodes[id].axis=axis;nodes[id].l=left;nodes[id].r=right;return id;
    }
    void visible(const Ray& r,int group,float& composite,float& local)const{
        int stack[64];int top=0;stack[top++]=0;
        const uint64_t bit=uint64_t(1)<<group;
        while(top>0){
            const auto& n=nodes[stack[--top]];
            if(!r.hits(n.box,n.groups&bit?local:composite))continue;
            if(n.l<0){
                for(int i=-n.l-1;i<n.r;i++){
                    const auto& f=faces[i];float t=r.hit(f);
                    if(f.group==group)local=std::min(local,t);
                    composite=std::min(composite,t);
                }
            }else{
                bool rev=r.d[n.axis]<0;
                stack[top++]=rev?n.l:n.r;stack[top++]=rev?n.r:n.l;
            }
        }
    }
};
static inline float amplitude(float d){
    float u=std::max(0.f,1.f-d/1.26f);return u*u;
}
extern "C" int shade(int vertices,const V*p,const V*n,const uint8_t*groups,int triangles,const int*ix,
                     int count,int threads,float*output){
    if(vertices<3||count<1||threads<1||triangles<1)return -1;
    Scene tree;tree.faces.reserve(triangles);
    for(int i=0;i<triangles;i++){
        int a=ix[3*i],b=ix[3*i+1],c=ix[3*i+2];
        if(std::min({a,b,c})<0||std::max({a,b,c})>=vertices||groups[a]>63||groups[b]!=groups[a]||groups[c]!=groups[a])return -2;
        tree.faces.push_back({p[a],p[b]-p[a],p[c]-p[a],(p[a]+p[b]+p[c])*(1.f/3),groups[a]});
    }
    tree.build(0,triangles);
    std::vector<V> disk;
    for(int k=0;k<count;k++){
        float f=(k+.5f)/count;
        float theta=k*2.39996323f,r=std::sqrt(f);
        disk.push_back({std::cos(theta)*r,std::sin(theta)*r,std::sqrt(1.f-f)});
    }
    std::atomic<int> next(0);
    auto render=[&](){
        while(true){
            int l=next.fetch_add(384);
            if(l>=vertices)return;
            for(int i=l;i<std::min(l+384,vertices);i++){
                if(output[2*i]<0)continue;
                V z=unit(n[i]);
                V x=unit(cross(z,std::abs(z.z)<.88f?V{0,0,1}:V{0,1,0}));
                V y=cross(z,x);
                V origin=p[i]+z*.0023f;
                float whole=0,part=0;
                for(auto& d:disk){
                    Ray ray(origin,x*d.x+y*d.y+z*d.z);
                    float c=1.26f,b=1.26f;
                    tree.visible(ray,groups[i],c,b);
                    whole+=amplitude(c);
                    part+=amplitude(b);
                }
                output[2*i]=1.f-whole/count;
                output[2*i+1]=1.f-part/count;
            }
        }
    };
    std::vector<std::thread> pool;
    for(int i=0;i<threads;i++)pool.emplace_back(render);
    for(auto& t:pool)t.join();
    return int(tree.nodes.size());
}
