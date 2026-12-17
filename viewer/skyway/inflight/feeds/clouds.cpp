// Orthographic light and height field sampled from the Flight atmosphere.
// All distances are in kilometres, the same coordinate system as clouds.cpp.
#define main environmentMain
#include "../../../../scripts/clouds.cpp"
#undef main

static V column(float x,float y,float seed){
    const float step=.039f;
    float trans=1,illum=0,altitude=0;
    for(float h=7.65f-step*seed;h>2.27f&&trans>.003f;h-=step){
        V p(x,y,h);
        float dens=density(p,h,2);
        if(dens<=.001f)continue;
        float absorb=1.f-expf(-step*dens*8.34f);
        float od=0,off=.041f,d=.103f;
        for(int i=0;i<7;i++){
            od+=density(p+sun*off,h+sun.z*off,0)*d;
            off+=d*1.22f;d*=1.68f;
            if(od>1.8f)break;
        }
        float powder=1.f-expf(-5.4f*dens);
        float l=expf(-5.4f*od)*(.641f+.254f*powder)+.27f*expf(-.86f*od);
        altitude+=trans*absorb*h;
        illum+=trans*absorb*l;
        trans*=1.f-absorb;
    }
    return V(1-trans,illum*.84f,altitude/7.65f);
}
int main(int argc,char** argv){
    if(argc!=4)return 1;
    const int w=atoi(argv[1]),h=atoi(argv[2]);
    sun=V(-.813,-.56,.082).unit();
    scenario=1;
    setup();
    std::vector<V> result(w*h);
    std::atomic<int> row=0;
    auto work=[&](){
        for(;;){
            int i=row.fetch_add(1);if(i>=h)break;
            float x=(i+.5f)*24.f/h-14;
            for(int j=0;j<w;j++){
                float y=(j+.5f)*20.f/w-10;
                float seed=randf(i*w+j);
                auto blend=[&](float x){
                    V value=column(x,y,seed);
                    if(y>7) value=mix(value,column(x,y-20,seed),sstep(7,10,y));
                    return value;
                };
                V v=blend(x);
                if(x>6)v=mix(v,blend(x-24),sstep(6,10,x));
                result[i*w+j]=v;
            }
        }
    };
    std::vector<std::thread> v;
    for(int i=0;i<6;i++)v.emplace_back(work);
    for(auto& t:v)t.join();
    FILE *f=fopen(argv[3],"wb");
    if(!f)return 2;
    fwrite(result.data(),sizeof(V),result.size(),f);
    return fclose(f)!=0;
}
