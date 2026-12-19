// The cloud layer above the estuary. Red stores low grazing light, green
// stores cloud cover and blue stores direct plus scattered daylight.
// No geography is baked here. The ground travels at a separate speed.
#define main clouds_main
#include "../clouds.cpp"
#undef main

namespace {
const V rim = V(.81f,-.58f,.064f).unit();
const V high = V(-.06f,-.54f,.84f).unit();

float light(V p, float z, V dir) {
    float depth=0, step=.067f;
    for(float t=.024f;t<8.5f&&depth<3.;t+=step,step*=1.68f){
        float h=z+dir.z*t+t*t/12764.f;
        if(h>7.65f)break;
        depth+=density(p+dir*t,h,0)*step;
    }
    return .84f*expf(-6.34f*depth)+.16f*expf(-.66f*depth);
}

V trace(V d,float seed) {
    float start=groundDistance(d.z,10.72f-7.65f);
    if(start>122)return {};
    float end=min(130.f,groundDistance(d.z,10.72f-2.27f));
    float step=min(.124f,.031f+.0017f*start);
    float t=start+step*seed,tr=1;
    V sum;
    while(t<end&&tr>.001f){
        V p=d*t;
        float z=10.72f+p.z+t*t/12764.f;
        float rho=density(p,z,t<36?2:1);
        if(rho<.0004f){t+=step*1.78f;continue;}
        float blocked=1.f-expf(-step*8.34f*rho);
        float fill=sstep(2.1f,6.32f,z);
        float contrast=1.f-expf(-rho*4.1f);
        float a=light(p,z,rim),b=light(p,z,high);
        float sunset=a*(.59f+.38f*contrast)+.064f*fill;
        float sunlit=b*(.69f+.19f*contrast)+.124f+.148f*fill;
        sum=sum+V(sunset,1.f,sunlit)*(blocked*tr);
        tr*=1.f-blocked;
        t+=step;
    }
    return sum;
}
}

int main(int argc,char**argv){
    if(argc!=5)return 1;
    const int w=atoi(argv[1]),h=w/4,samples=atoi(argv[2]),threads=atoi(argv[3]);
    if(w<256||w>8192||w%4||samples<1||samples>32||threads<1||threads>16)return 1;
    setup();
    scenario=2;
    std::vector<V> out(size_t(w)*h);
    std::atomic<int> row=0;
    auto work=[&](){
        for(;;){
            int y=row.fetch_add(1);if(y>=h)break;
            if(y%(h/8)==0)fprintf(stderr,"Clouds %d / %d\n",y,h);
            for(int x=0;x<w;x++){
                V a;
                for(int s=0;s<samples;s++){
                    unsigned i=unsigned(y*w+x)*samples+s;
                    float ox=(float(s)+randf(i+42))/samples;
                    float oy=fmodf(s*.618033988f+randf(y*w+x+342),1);
                    float u=(.5f-(x+ox)/w)*2*PI,v=(y+oy)*2*PI/w;
                    V d(cosf(u)*cosf(v),sinf(u)*cosf(v),-sinf(v));
                    a=a+trace(d,randf(i+50044));
                }
                out[size_t(y)*w+x]=a*(1.f/samples);
            }
        }
    };
    std::vector<std::thread> v;
    for(int i=1;i<threads;i++)v.emplace_back(work);
    work();
    for(auto& t:v)t.join();
    FILE *f=fopen(argv[4],"wb");if(!f)return 2;
    size_t written=fwrite(out.data(),sizeof(V),out.size(),f);
    return fclose(f)||written!=out.size();
}
