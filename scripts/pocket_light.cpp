// Fixed studio floor. Trace against the same indexed meshes that ship in the
// viewer. The shadow is only shown when those meshes are assembled.
#include "pocket_bake.cpp"

static bool blocked(const Scene& tree,const Ray& r,float distance) {
    int stack[64]={0},top=1;
    while(top){
        const auto& n=tree.nodes[stack[--top]];
        if(!r.hits(n.box,distance))continue;
        if(n.l<0){
            for(int i=-n.l-1;i<n.r;i++)if(r.hit(tree.faces[i])<distance)return true;
        }else{
            bool rev=r.d[n.axis]<0;
            stack[top++]=rev?n.l:n.r;stack[top++]=rev?n.r:n.l;
        }
    }
    return false;
}
struct Light { V point, normal; float flux; };

extern "C" void floorlight(const V* p,int count,const int* ix,const Light* lights,
                           int samples,int size,float* out) {
    Scene tree;tree.faces.reserve(count);
    for(int i=0;i<3*count;i+=3){
        V a=p[ix[i]],b=p[ix[i+1]],c=p[ix[i+2]];
        tree.faces.push_back({a,b-a,c-a,(a+b+c)*(1.f/3),0});
    }
    tree.build(0,count);
    std::atomic<int> next(0);
    auto render=[&](){
        while(true){
            int row=next.fetch_add(1);if(row>=size)return;
            for(int col=0;col<size;col++){
                V origin={35+112*((col+.5f)/size-.5f),112*(.5f-(row+.5f)/size),0};
                float sum=0,energy=0;
                for(int i=0;i<samples;i++){
                    const Light& l=lights[i];
                    bool sky=l.normal.z==0;
                    V delta=sky?l.point:l.point-origin;
                    float dist=sky?120:std::sqrt(dot(delta,delta));
                    V d=sky?delta:delta*(1/dist);
                    float w=sky?l.flux:l.flux*d.z*std::max(0.f,dot(d,l.normal))/(dist*dist);
                    sum+=w;
                    if(!blocked(tree,Ray(origin,d),dist))energy+=w;
                }
                out[row*size+col]=energy/sum;
            }
        }
    };
    std::thread a(render),b(render),c(render);render();a.join();b.join();c.join();
}
