// Precompute soft transport from the two open sides and the overhead
// luminaires. The probe grid is rigid in airplane metres and uses the
// actual seat, bulkhead, bin, galley and stair geometry as occluders.
#include "../pocket_bake.cpp"
#include <fstream>
#include <cstdlib>

constexpr int X=576,Y=72,Z=56;
constexpr float pitch=7.f/Y;
constexpr float origin=2.0f;

float visibility(const Scene& tree,V p,V q,float k) {
    V g=q-p;
    float len=std::sqrt(dot(g,g));
    Ray r(p,g*(1.f/len));
    float a=len,b=len;
    tree.visible(r,0,a,b);
    // Area-light falloff with a little diffuse fill from the first surface.
    float lit=std::min(1.f,a*.88f);
    return a>=len-.06f ? 1.f : k*lit;
}
void bake(Scene& tree,int samples,unsigned char* out){
    std::atomic<int> next(0);
    auto render=[&](){
        while(true){
            int row=next.fetch_add(1);
            if(row>=Y*Z)return;
            int y=row%Y,z=row/Y;
            for(int x=0;x<X;x++){
                V p={origin+(x+.5f)*pitch,(y-Y*.5f+.5f)*pitch,5.08f+(z+.5f)*pitch};
                bool upper=p.z>7.81;
                float aisle=upper ? .975f : 1.31f;
                if(upper && p.x<17)aisle=1.28f;
                float roof=upper ? 10.02f : 7.25f;
                float warm=0,port=0,star=0;
                for(int i=0;i<samples;i++){
                    float a=2.39996323f*i;
                    float r=std::sqrt((i+.5f)/samples);
                    float dx=r*std::cos(a),dy=r*std::sin(a);
                    float h=std::max(.19f,roof-p.z);
                    float w=.37f+h*.71f;
                    float wz=.44f+.57f*(1.f-r*r);
                    for(int s:{-1,1}){
                        V q={p.x+dx*w,s*aisle+dy*.5f,roof-.085f*r};
                        V d=q-p;
                        float weight=wz*(.75f+h*.36f)/(1.f+.73f*dot(d,d));
                        warm+=visibility(tree,p,q,.45f)*weight;
                        float gap=3.63f-s*p.y;
                        float ground=upper ? 7.94f : 5.18f;
                        q={p.x+dx*gap,s*3.63f,ground+1.31f+dy*1.1f};
                        float sky=visibility(tree,p,q,.32f)/(1+.14f*gap);
                        (s<0?port:star)+=sky;
                    }
                }
                auto encode=[&](float v){
                    return (unsigned char)(255.f*std::sqrt(std::clamp(v/samples,0.f,1.f))+.5f);
                };
                int offset=((z/7*Y+y)*(X*7)+z%7*X+x)*3;
                out[offset]=encode(port);
                out[offset+1]=encode(warm*1.46f);
                out[offset+2]=encode(star);
            }
        }
    };
    std::thread a(render),b(render),c(render);
    render();a.join();b.join();c.join();
}
int main(int argc,char**argv){
    if(argc!=4)return 1;
    std::ifstream in(argv[1],std::ios::binary);
    Scene tree;V v[3];
    while(in.read(reinterpret_cast<char*>(v),sizeof(v))){
        tree.faces.push_back({v[0],v[1]-v[0],v[2]-v[0],(v[0]+v[1]+v[2])*(1.f/3),0});
    }
    if(!in.eof()||tree.faces.empty())return 2;
    tree.build(0,tree.faces.size());
    std::vector<unsigned char> bytes(X*Y*Z*3);
    std::printf("%zu triangles, %d probes, %d samples\n",tree.faces.size(),X*Y*Z,std::atoi(argv[3]));
    std::fflush(stdout);
    bake(tree,std::atoi(argv[3]),bytes.data());
    std::ofstream out(argv[2],std::ios::binary);
    out.write(reinterpret_cast<char*>(bytes.data()),bytes.size());
    return out.good()?0:3;
}
