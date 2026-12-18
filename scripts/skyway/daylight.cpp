// Relight the actual Flight 7 cloud field. Store transport, not coloured
// photographs. The red and blue channels integrate two light paths through
// each volume and the green channel is diffuse skylight. Distances in km.
#define main clouds_main
#include "../clouds.cpp"
#undef main

namespace {
const V low = V(.81f,-.58f,.012f).unit();
const V high = V(-.06f,-.54f,.84f).unit();

float scatter(V p,float z,V dir,float powder) {
    float depth=0,offset=.032f,span=.075f;
    for(int i=0;i<10 && depth<2.8f;++i){
        float h=z+dir.z*offset+offset*offset/12764.f;
        if(h>7.65f)break;
        depth+=density(p+dir*offset,h,0)*span;
        offset+=span*1.14f;span*=1.68f;
    }
    return (.62f+.27f*powder)*expf(-5.4f*depth)+.22f*expf(-.73f*depth);
}

V trace(V d,float seed) {
    // Above the limb keep the original high-altitude cirrus in transmission.
    if(d.z>-.031f){
        float t=2.24f/max(.023f,d.z+.04f);
        float a=t*(d.x*.483f+d.y*.196f),b=t*(d.y*.136f-d.x*.064f);
        b+=n2(a*.33f,b*.67f)*.355f;
        float m=n2(a,b)*.396f+.281f*n2(a*2.1f,b*2.3f)+.167f*n2(a*4.8f,b*5.111f);
        m+=.079f*n2(a*9.67f,b*10.342f)+.049f*n2(a*19.417f,b*20.8f)+.028f*n2(a*39.54f,b*42.46f);
        float veil=sstep(.465f,.82f,m)*sstep(-.012f,.056f,d.z);
        return white*veil;
    }
    float first=groundDistance(d.z,10.72f-7.65f);
    if(first>170)return {};
    float end=min(174.f,groundDistance(d.z,10.72f-2.27f));
    float step=max(.027f,min(.167f,first*.00178f+.022f));
    float t=first+seed*step,trans=1;
    V sum;
    for(int i=0;i<500&&t<end&&trans>.003f;++i) {
        V p=d*t;
        float h=10.72f+p.z+t*t/12764.f;
        float rho=density(p,h,t<33?2:1);
        if(rho<.0005f){t+=step*1.72f;continue;}
        float opacity=1-expf(-step*8.34f*rho);
        float up=sstep(2.4f,7.22f,h);
        float powder=1-expf(-5.4f*rho);
        float a=scatter(p,h,low,powder), b=scatter(p,h,high,powder);
        float falloff=expf(-.014f*max(0.f,t-4.f));
        float fill=.20f+.39f*up+.27f*b+.076f*a;
        V path(a*(.77f+.21f*up),fill,b*(.73f+.22f*up));
        sum=sum+path*(trans*opacity*falloff);
        trans*=1-opacity;
        t+=step;
    }
    if(trans>.002f) {
        float s=min(204.f,groundDistance(d.z,10.72f));
        float x=d.x*s,y=d.y*s;
        float land=sstep(.46f,.60f,n2(x*.058f,y*.061f));
        float shadow=coverage(x+5*high.x,y+5*high.y);
        float strat=.58f*n2(x*1.18f,y*1.18f)+.29f*n2(x*3.16f,y*3.16f)+.13f*n2(x*7.7f,y*7.7f);
        float cloud=sstep(.56f,.76f,strat)*sstep(.06f,.41f,shadow);
        V terrain=V(.028f*land,.054f+.104f*land,.033f+.087f*land);
        V bottom=mix(terrain,V(.34f,.65f,.57f),cloud)*(1.12f-.73f*shadow);
        sum=sum+bottom*(trans*expf(-.02f*max(0.f,s-10.f)));
    }
    return sum;
}

// Single scattering along a ray from a cabin at 10.72 km. The ground cuts
// off solar paths. RGB extinction includes the ozone layer (Chappuis band).
constexpr float R=6371.f;
const V rayleigh(.005802f,.013558f,.0331f),aerosol(.0045f,.0045f,.0045f),ozone(.00065f,.00188f,.000085f);
inline V densityAt(float h) {
    return {expf(-h/8),expf(-h/1.35f),max(0.f,1.f-abs(h-25.f)/15.f)};
}
inline V extinct(V integral) {
    auto od=rayleigh*integral.x+aerosol*integral.y+ozone*integral.z;
    return {expf(-od.x),expf(-od.y),expf(-od.z)};
}
float distanceToTop(float r,float along) {
    return sqrtf(along*along+(R+83.f-r)*(R+83.f+r))-along;
}
V transmission(float r,float along) {
    if(along<0.f&&along*along>(r-R)*(r+R))return {};
    float len=distanceToTop(r,along);
    V depth;
    for(int i=0;i<24;i++){
        float t=(i+.5f)*len/24.f;
        depth=depth+densityAt(sqrtf(r*r+t*(t+2*along))-R);
    }
    return extinct(depth*(len/24.f));
}
V air(float solar,float view,float cosAz) {
    float mu=solar*view+cosAz*sqrtf(max(0.f,(1-solar*solar)*(1-view*view)));
    float g=.794f;
    float phaseR=3*(1+mu*mu)/(16*PI);
    float phaseM=3*(1-g*g)*(1+mu*mu)/(8*PI*(2+g*g)*powf(1+g*g-2*g*mu,1.5f));
    float r=R+10.72f;
    float len=distanceToTop(r,r*view),step=len/56.f;
    V depth,light;
    for(int i=0;i<56;++i) {
        float t=(i+.5f)*step;
        float height=sqrtf(r*r+t*(t+2*r*view));
        V amount=densityAt(max(.0f,height-R))*step;
        V tr=extinct(depth+amount*.5f)*transmission(height,r*solar+t*mu);
        depth=depth+amount;
        light=light+tr*(rayleigh*(amount.x*phaseR)+aerosol*(amount.y*phaseM*.90f));
    }
    return light*V(18.9f,18.3f,17.42f);
}
} // namespace

int main(int argc,char** argv) {
    if(argc!=5)return 1;
    int width=atoi(argv[1]),samples=atoi(argv[2]),threads=atoi(argv[3]);
    if(width<0||width>8192||samples<1||threads<1||threads>8)return 1;
    setup();
    bool atmosphereOnly=width==0;
    if(atmosphereOnly)width=8*96;
    int height=atmosphereOnly?8*128:width/2;
    std::vector<V> out(size_t(width)*height);
    std::atomic<int> row=0;
    auto work=[&](){
        for(;;){
            int y=row.fetch_add(1);if(y>=height)break;
            if(y%(height/8)==0)fprintf(stderr,"Sky %d / %d\n",y,height);
            for(int x=0;x<width;x++){
                V a;
                if(atmosphereOnly){
                    int slice=x/96+8*(y/128);
                    float az=(x%96)/95.f;
                    float h=(y%128)/127.f;
                    float sun=(slice-20)/43.f;
                    // Sample the limb and low elevation sun more densely.
                    float z=sun<0?sun*.43f:sun*(.23f+.77f*sun);
                    a=air(z,1.0575f*h*h-.0575f,1-2*az*az);
                }else {
                    unsigned idx=(y*width+x)*samples;
                    for(int j=0;j<samples;j++){
                        float ox=(j+randf(idx+j+42))/samples;
                        float oy=fmodf(j*.618033988f+randf(y*width+x+342),1);
                        float u=(.5f-(x+ox)/width)*2*PI,v=(.5f-(y+oy)/height)*PI;
                        V d(cosf(u)*cosf(v),sinf(u)*cosf(v),sinf(v));
                        a=a+trace(d,randf(idx+j+50044))*(1.f/samples);
                    }
                }
                out[size_t(y)*width+x]=a;
            }
        }
    };
    std::vector<std::thread> v;
    for(int i=0;i<threads;i++)v.emplace_back(work);
    for(auto& t:v)t.join();
    FILE *f=fopen(argv[4],"wb");if(!f)return 2;
    auto ok=fwrite(out.data(),sizeof(V),out.size(),f)==out.size();
    return fclose(f)||!ok;
}
