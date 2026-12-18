// Cloud colour and transmission for the interactive night panorama. The
// WebGL sky supplies celestial objects at runtime, even at full zoom.
#define main clouds_main
#include "../clouds.cpp"
#undef main

namespace {
struct Atmosphere {
    V colour;
    float trans;
};

V night_air(V ray) {
    const float cosS=ray.dot(sun), alt=max(0.f,ray.z+.059f);
    const float horizon=expf(-alt*7.7f);
    const float halo=unit(.5f+.5f*cosS);
    V sky=mix(V(.00045f,.00111f,.00335f),V(.0069f,.0176f,.0389f),horizon);
    sky=sky+V(.0038f,.0047f,.0048f)*expf(-abs(alt-.010f)*55.f);
    sky=sky+V(.049f,.052f,.055f)*(expf(-abs(alt-.010f)*60.f)*powf(halo,2.4f));
    sky=sky+V(.426f,.636f,1.f)*(.014f/(1.f+83.f*max(0.f,1.f-cosS)));
    if(ray.z>-.033f) {
        float t=2.24f/max(.024f,ray.z+.04f);
        float a=t*(ray.x*.483f+ray.y*.196f),b=t*(ray.y*.136f-ray.x*.064f);
        b+=n2(a*.33f,b*.67f)*.355f;
        float m=n2(a,b)*.396f+.281f*n2(a*2.1f,b*2.3f)+.167f*n2(a*4.8f,b*5.111f);
        m+=.079f*n2(a*9.67f,b*10.342f)+.049f*n2(a*19.417f,b*20.8f)+.028f*n2(a*39.54f,b*42.46f);
        float veils=sstep(.517f,.83f,m)*sstep(-.008f,.075f,ray.z);
        sky=sky+mix(direct,white,.28f)*(veils*.009f*(.36f+halo*halo));
    }
    return sky;
}

Atmosphere trace(V ray,float seed) {
    V sky=night_air(ray);
    float first=groundDistance(ray.z,10.72f-7.65f);
    if(first>170)return {sky,0};
    float base=groundDistance(ray.z,10.72f-2.27f);
    float terrain=groundDistance(ray.z,10.72f);
    V light;
    float tr=cumulus(ray,first,min(base,174.f),seed,sky,light);
    const float haze=expf(-.012f*max(0.f,terrain-10.f));
    V air=mix(V(.0026f,.0062f,.0128f),sky,sstep(43.f,195.f,terrain));
    return {light+air*(tr*(1-haze)),tr*haze};
}
}
int main(int argc,char**argv){
    if(argc!=4)return 1;
    const int w=atoi(argv[1]),h=w/2,samples=atoi(argv[2]);
    if(w<1024||w>16384||w%4!=0||samples<1||samples>64)return 1;
    scenario=2;
    sun=V(-.734f,-.550f,.389f).unit();
    direct=V(.548f,.755f,1.f);ambient=V(.0035f,.0072f,.0176f);strength=.053f;
    setup();
    // Open a few gaps in the 2D weather map, preserving the 3D cloud detail.
    for(unsigned j=0;j<=N;j++)for(unsigned i=0;i<=N;i++) {
        // Invert the first coverage octave to lighten the column above
        // the delta. Modify periodic border copies identically.
        float x=(int(i&mask)-128+12.31f)/.102f-32.f;
        float y=((j&mask)-16.765f)/.112f-20.f;
        float clearing=expf(-x*x/188.f-y*y/127.f);
        noise[j*(N+1)+i]*=.947f*(1.f-.193f*clearing);
    }
    std::vector<Atmosphere> out(size_t(w)*h);
    std::atomic<int> row=0;
    auto work=[&](){
        while(true){
            int y=row.fetch_add(1);if(y>=h)break;
            if(y%(max(1,h/10))==0) fprintf(stderr,"Night sky %d / %d\n",y,h);
            const int count=y<h/2?1:samples;
            for(int x=0;x<w;x++){
                V a;
                float tr=0;
                for(int s=0;s<count;s++){
                    unsigned idx=unsigned(y*w+x)*samples+s;
                    float ox=(float(s)+randf(idx+42))/count;
                    float oy=fmodf(s*.618033988f+randf(y*w+x+342),1);
                    float u=(.5f-(x+ox)/w)*2*PI,v=(.5f-(y+oy)/h)*PI;
                    V d(cosf(u)*cosf(v),sinf(u)*cosf(v),sinf(v));
                    auto q=trace(d,randf(idx+50044));
                    a=a+q.colour;
                    tr+=q.trans;
                }
                out[size_t(y)*w+x]={a*(1.f/count),tr/count};
            }
        }
    };
    std::thread a(work),b(work),c(work);
    work();a.join();b.join();c.join();
    FILE *f=fopen(argv[3],"wb");
    if(!f)return 2;
    size_t written=fwrite(out.data(),sizeof(Atmosphere),out.size(),f);
    return fclose(f)!=0||written!=out.size();
}
