// Standalone high-altitude equirectangular light probe, in linear radiance.
// Input units are kilometres. A curved atmosphere surrounds two procedural
// cloud layers. Supersampling integrates the density along both view and sun.
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
#include <chrono>
using std::abs;
using std::min;
using std::max;
constexpr float PI=3.14159265359f;
struct V {
    float x,y,z;
    V(float a=0,float b=0,float c=0):x(a),y(b),z(c){}
    V operator+(V a) const {return {x+a.x,y+a.y,z+a.z};}
    V operator-(V a) const {return {x-a.x,y-a.y,z-a.z};}
    V operator*(float f) const {return {x*f,y*f,z*f};}
    V operator*(V a) const {return {x*a.x,y*a.y,z*a.z};}
    float dot(V a) const {return x*a.x+y*a.y+z*a.z;}
    V unit() const {return *this*(1.f/sqrtf(dot(*this)));}
};
V sun=V(-.56,-.642,.96).unit();
V white(1,1,1),direct(1.0,.959,.892),ambient(.373,.518,.737);
float strength=1,fac=1;
int scenario=0;
inline float unit(float f){return max(0.f,min(1.f,f));}
inline float sstep(float a,float b,float x){
    x=unit((x-a)/(b-a));return x*x*(3-2*x);
}
inline float smooth(float x){return x*x*(3-2*x);}
inline float mix(float a,float b,float x){return a+(b-a)*x;}
inline V mix(V a,V b,float x){return a+(b-a)*x;}
inline unsigned shuffle(unsigned a) {
    a^=a>>16;a*=0x7feb352d;a^=a>>15;a*=0x846ca68b;a^=a>>16;return a;
}
inline float randf(unsigned a){return (shuffle(a)>>8)*(1.f/16777216);}
constexpr unsigned N=128,mask=N-1;
alignas(64) float noise[(N+1)*(N+1)*(N+1)];
void setup() {
    float *p=noise;
    for(unsigned z=0;z<=N;z++)
        for(unsigned y=0;y<=N;y++)
            for(unsigned x=0;x<=N;x++)
                *p++=randf((x&mask)+N*((y&mask)+N*(z&mask))+81361);
}
inline float bilerp(const float *p,float u,float v) {
    return mix(mix(p[0],p[1],u),mix(p[N+1],p[N+2],u),v);
}
inline float n2(float x,float y) {
    int a=floorf(x),b=floorf(y);
    int idx=(a&mask)+(N+1)*(b&mask);
    return bilerp(noise+idx,smooth(x-a),smooth(y-b));
}
inline float n3(V v) {
    int a=floorf(v.x),b=floorf(v.y),c=floorf(v.z);
    const float *p=noise+(a&mask)+(N+1)*((b&mask)+(N+1)*(c&mask));
    float x=smooth(v.x-a),y=smooth(v.y-b);
    return mix(bilerp(p,x,y),bilerp(p+(N+1)*(N+1),x,y),smooth(v.z-c));
}
inline V warp(V p){
    return {1.8f*p.y+1.013f*p.x,1.8f*p.x-1.013f*p.y,2.073f*p.z};
}
inline float coverage(float x,float y) {
    float a=x*.102f-12.31f,b=y*.112f+16.765f;
    float f=.48f*n2(a,b)+.315f*n2(2.07f*b-.54f*a,2.07f*a+.54f*b)+.205f*n2(5.812f*a+9.061f,5.812f*b);
    return unit((scenario==2?.253f:.523f)+(f-.49f)*2.54f);
}
inline float density(V p,float z,int detail) {
    float h=(z-2.27f)/5.38f;
    if(h<=0.f||h>=1.f)return 0;
    float cl=coverage(p.x-.41f*h,p.y+.977f*h);
    if(cl<.285f||h>cl+.086f)return 0;
    float cap=sstep(0,.088f,h)*sstep(cl+.052f,.015f,h);
    V a(p.x*.62f+21.33f,p.y*.645f-23.124f,h*4.63f);
    a.x+=.26f*n2(a.x*1.63f,a.y*1.73f);
    float v=.58f*n3(a);
    a=warp(a);v+=.266f*n3(a);
    a=warp(a);v+=.154f*n3(a);
    float m=.585f*cl+.596f*cap+.841f*v-1.218f;
    if(m<-.095f)return 0;
    a=warp(a);
    float k=.182f*(n3(a)-.61f);a=warp(a);
    k+=.118f*(n3(a)-.553f);a=warp(a);
    if(detail>0)k+=.077f*(n3(a)-.53f);
    if(detail>1){a=warp(a);k+=.041f*(n3(a)-.52f);a=warp(a);k+=.021f*(n3(a)-.57f);}
    return unit((m+k)*5.39f)*cap;
}
inline float groundDistance(float dz,float height){
    // Local earth tangent through the observer. Return first intersection.
    constexpr float R=6382;
    float v=R*dz;
    float b=v*v-2*R*height;
    if(b<=0||v>0)return 1e5;
    return (-v-sqrtf(b));
}
float cumulus(V ray,float a,float b,float seed,V sky,V& accum) {
    constexpr float altitude=10.72f;
    float az=ray.z;float phase=ray.dot(sun);
    float trans=1;
    float step=max(.032f,min(.167f,a*.00178f+.025f));
    float t=a+seed*step,last=.5f;
    int count=0;
    float glow=.34f+1.05f*powf(unit((phase+.39f)*.725f),4.8f);
    V rim=mix(white,V(1.17,1.135,1.11),unit(phase));
    while(t<b&&trans>.0028f&&count++<430){
        V p=ray*t;
        float z=altitude+p.z+t*t*(1.f/12764);
        float dens=density(p,z,(t<33?2:1));
        if(dens<=.0007f){
            t+=last<.08f?step*2.15f:step;
            last=0;
            continue;
        }
        if(last==0&&t>a+step){
            float j=t-step;
            V pm=ray*j;
            float zm=altitude+pm.z+j*j*(1.f/12764);
            float extra=density(pm,zm,j<33?2:1);
            if(extra>.0007f){t=j;p=pm;z=zm;dens=extra;}
        }
        float thick=step*dens*8.34f;
        float atten=expf(-thick);
        float od=0;
        float off=.041f,d=.103f;
        for(int i=0;i<7;i++){
            od+=density(p+sun*off,z+sun.z*off,0)*d;
            off+=d*1.22f;d*=1.68f;
            if(od>1.8f)break;
        }
        float powder=1.f-expf(-5.4f*dens);
        float height=sstep(2.4f,6.8f,z);
        float l=expf(-5.4f*od)*(.641f+.254f*powder)+.27f*expf(-.86f*od)+.087f*height;
        V mult=ambient*(.22f+.334f*height+.23f*expf(-1.24f*od));
        V col=mult+direct*rim*((1.17f+glow*.42f)*l*strength);
        col=col*(.92f+height*.164f);
        float visibility=expf(-max(0.f,t-3.8f)*.0223f);
        V air=mix(ambient*.835f,sky,.84f*sstep(25,149,t));
        col=mix(air,col,visibility);
        accum=accum+col*(trans*(1-atten));
        trans*=atten;
        t+=step;last=dens;
    }
    return trans;
}
// Artificial coastline and towns for the overnight cabin study. Distances
// are in km, terrain lighting is emitted radiance. No ground imagery.
inline float axis(float x) {return abs(x-roundf(x));}
inline unsigned pointKey(int x,int y,int z=0){
    return unsigned(x)*1831453943u ^ unsigned(y)*2967892781u ^ unsigned(z)*671178719u;
}
inline V stars(V d){
    if(d.z<-.018f)return {};
    float scale=23.f;
    float x=d.x*scale,y=d.y*scale,z=d.z*scale;
    unsigned k=pointKey(floorf(x),floorf(y),floorf(z));
    float vx=(x-floorf(x))-.075f-.85f*randf(k+165);
    float vy=(y-floorf(y))-.075f-.85f*randf(k+123);
    float vz=(z-floorf(z))-.075f-.85f*randf(k+129);
    float dot=d.x*vx+d.y*vy+d.z*vz;
    float rr=max(0.f,vx*vx+vy*vy+vz*vz-dot*dot);
    float sparkle=randf(k+472),mag=powf(sparkle,9.f);
    float l=expf(-rr/(.000048f+.000057f*mag))*(.183f+9.81f*mag);
    l*=sstep(-.018f,.16f,d.z)*sstep(.44f,.0f,abs(dot));
    return mix(V(.69,.82,1),V(1,.84,.64),randf(k+17))*l;
}
inline V towns(float x,float y,float blur){
    float px=x+.49f*n2(.109f*x,.108f*y),py=y+.35f*n2(.154f*y,.15f*x);
    float strait=.48f*n2(px*.027f-2.f,py*.021f)+.29f*n2(py*.061f,px*.055f)+.15f*n2(px*.18f,py*.18f)+.08f*n2(px*.56f,py*.51f);
    float river=abs(py+.19f*px-12.14f+5.73f*n2(px*.084f,py*.012f)+2.05f*n2(.515f*px,.072f*py));
    float land=sstep(.353f,.384f,strait)*sstep(.09f,.192f,river);
    float u=.177f*px+.261f,v=.177f*py+.48f;
    float inner=9.f,outer=9.f,nearest=.0f,spread=.0f;
    for(int j=-1;j<2;++j)for(int i=-1;i<2;++i){
        int a=floorf(u)+i,b=floorf(v)+j;
        unsigned p=pointKey(a,b,24);
        float dx=(a+.14f+.72f*randf(p+1))-u,dy=(b+.13f+.74f*randf(p+2))-v;
        float r=dx*dx+dy*dy;
        if(r<inner){outer=inner;inner=r;nearest=randf(p+3);spread=randf(p+8);}
        else if(r<outer)outer=r;
    }
    float dist=sqrtf(inner),border=sqrtf(outer)-dist;
    float sprawl=.44f*n2(px*.17f,py*.18f)+.28f*n2(py*.33f,px*.29f)+.17f*n2(y*.83f,x*.78f)+.11f*n2(2.07f*x,2.1f*y);
    float concentration=sprawl+.24f*expf(-5.4f*dist)+.038f*nearest;
    float lit=land*sstep(.602f,.798f,concentration);
    float conurbation=land*sstep(.53f,.78f,concentration);
    float theta=spread*PI;
    float a=x+.21f*(n2(x*.325f,y*.334f)-.5f),b=y+.17f*(n2(y*.52f,x*.51f)-.5f);
    float ix=(a*cosf(theta)+b*sinf(theta)),iy=(b*cosf(theta)-a*sinf(theta));
    float line=min(axis(ix*4.11f),axis(iy*9.15f));
    float network=sstep(.075f+blur*.11f,.0f,line);
    float highway=sstep(.01f+blur*.016f,.0f,border)*land*sstep(.37f,.54f,sprawl);
    float lanes=sstep(.066f+blur*.087f,.015f,axis((py+.91f*px+6.6f*n2(px*.049f,py*.019f))*.061f)*7.f);
    float lamps=randf(pointKey(floorf(x*84.f),floorf(y*81.f)));
    float whitepoints=randf(pointKey(floorf(x*28.f),floorf(y*29.f)));
    float mask=sstep(.33f,.71f,n2(x*8.15f,y*8.19f)+.14f*lamps);
    float local=(network*(.092f+.52f*lamps)+.124f*powf(lamps,14.f))*mask;
    float main=(highway*.121f+lanes*.147f*land)*(.17f+.83f*lamps);
    V electric=mix(V(1.f,.502f,.173f),V(.905f,.898f,1.f),sstep(.833f,.975f,whitepoints));
    V warm(.24f,.089f,.028f);
    return V(.0015f,.0033f,.008f)+warm*(conurbation*.083f+lit*.14f)+
        (V(1.f,.348f,.067f)*main+electric*(local*lit))*mix(1.f,.48f,blur);
}
V midnight(V d,float seed){
    const float cosS=d.dot(sun),dz=d.z;
    float alt=max(0.f,dz+.059f);
    float halo=unit(.5f+.5f*cosS);
    float layer=expf(-alt*7.7f);
    float seam=expf(-abs(alt-.010f)*60.f);
    V sky=mix(V(.00065f,.0016f,.0047f),V(.0105f,.026f,.061f),layer);
    sky=sky+V(.049f,.052f,.055f)*(seam*powf(halo,2.4f))+stars(d);
    float mu=max(0.f,1.f-cosS);
    sky=sky+V(.426f,.636f,1.f)*(.024f/(1.f+135.f*mu)+.167f/(1.f+17312.f*mu));
    if(cosS>.99997f) {
        V dir=(d-sun)*215.f;
        float r2=dir.dot(dir);
        if(r2<1.f){
            float lit=sstep(-.025f,.03f,dir.y*.74f-dir.x*.50f+sqrtf(1.f-r2)*.7f);
            float maria=.64f+.31f*n3(dir*2.7f)+.08f*n3(dir*6.8f);
            sky=V(1.f,.935f,.843f)*((.036f+lit*7.9f)*maria);
        }
    }
    float first=groundDistance(d.z,10.72f-7.65f);
    if(first>170)return sky;
    float base=groundDistance(d.z,10.72f-2.27f);
    float terrain=groundDistance(d.z,10.72f),t=min(terrain,212.f);
    float haze=expf(-.022f*(t-8.f));
    V ground=towns(d.x*t,d.y*t,unit((t-11)*.016f));
    V bottom=mix(sky,ground,haze);
    V light(0.f,0.f,0.f);
    float tr=cumulus(d,first,min(base,174.f),seed,sky,light);
    return bottom*tr+light;
}
V atmosphere(V d,float seed) {
    if(scenario==2)return midnight(d,seed);
    float cosS=d.dot(sun);
    float edge=unit((d.z+.062f)*1.13f);
    float air=expf(-edge*5.11f);
    float g=powf(unit(cosS),4.8f);
    V horizon=mix(V(.89f,1.229f,1.673f),V(1.83f,1.93f,2.018f),g);
    V sky=mix(V(.049f,.156f,.354f)+V(.023f,.069f,.167f)*(1-edge),horizon,air);
    float lower=sstep(-.018f,-.076f,d.z);
    sky=mix(sky,horizon*.944f+white*.122f,lower);
    if(scenario==1){
        horizon=mix(V(.682f,.551f,.566f),V(2.85f,1.39f,.754f),powf(unit(cosS),3.12f));
        sky=mix(V(.006f,.028f,.086f),V(.148f,.265f,.519f),expf(-edge*3.48f));
        sky=mix(sky,horizon,expf(-edge*15.f));
        sky=mix(sky,horizon*.85f,lower);
    }
    float mu=std::max(0.f,1.f-cosS);
    sky=sky+direct*(1.f/(.99f+205.f*mu)*1.89f+7.186f*expf(-713.f*mu));
    // High wisp layer, streaked along the prevailing wind.
    if(d.z>-.033f) {
        float t=2.24f/max(.024f,d.z+.04f);
        float a=t*(d.x*.483f+d.y*.196f),b=t*(d.y*.136f-d.x*.064f);
        b+=n2(a*.33f,b*.67f)*.355f;
        float m=n2(a,b)*.396f+.281f*n2(a*2.1f,b*2.3f)+.167f*n2(a*4.8f,b*5.111f);
        m+=.079f*n2(a*9.67f,b*10.342f)+.049f*n2(a*19.417f,b*20.8f)+.028f*n2(a*39.54f,b*42.46f);
        float veils=sstep(.517f,.83f,m)*sstep(-.008f,.075f,d.z);
        sky=sky+mix(direct,white,.28f)*(veils*.138f*strength);
    }
    float first=groundDistance(d.z,10.72f-7.65f);
    if(first>170)return sky;
    float base=groundDistance(d.z,10.72f-2.27f);
    float water=groundDistance(d.z,10.72f);
    float t=min(204.f,water);
    float v=expf(-.0285f*(t-8.f));
    V land=mix(V(.038,.108,.174),V(.205,.251,.249),sstep(.462f,.60f,n2(t*d.x*.058f,t*d.y*.061f)));
    float shoal=.57f+.31f*n2(t*d.x*.526f,t*d.y*.561f)+.12f*n2(t*d.x*2.254f,t*d.y*2.246f);
    V haze=mix(V(.461,.662,.914),sky,sstep(15,100,t));
    if(scenario==1){haze=mix(ambient*.64f,sky,sstep(15,86,t));land=land*.16f;}
    // A lower haze layer above distant terrain, plus cloud shadows displaced down-sun.
    float shadow=coverage(d.x*t+sun.x*5,d.y*t+sun.y*5);
    float strat=n2(d.x*t*1.18f,d.y*t*1.18f)*.58f+n2(d.x*t*3.16f,d.y*t*3.16f)*.29f+n2(d.x*t*7.7f,d.y*t*7.7f)*.13f;
    V surface=mix(land*shoal,white*(.72f*strength),sstep(.56f,.76f,strat)*sstep(.06f,.41f,shadow));
    surface=surface*(1.22f-.766f*shadow)+ambient*.112f;
    V bottom=mix(haze,surface,v);
    V light(0,0,0);
    float tr=cumulus(d,first,min(base,174.f),seed,sky,light);
    return bottom*tr+light;
}
int main(int argc,char**argv){
    if(argc<6)return 1;
    int w=atoi(argv[1]);int h=w/2;int samples=atoi(argv[2]);int threads=atoi(argv[3]);
    scenario=atoi(argv[4]);
    if(scenario==1){
        sun=V(-.813,-.56,.082).unit();
        direct=V(1.f,.622f,.344f);ambient=V(.126f,.197f,.379f);strength=.488f;
    }
    if(scenario==2){
        sun=V(-.734f,-.550f,.389f).unit();
        direct=V(.45f,.68f,1.f);ambient=V(.007f,.014f,.034f);strength=.028f;
    }
    setup();auto start=std::chrono::steady_clock::now();
    std::vector<V> out(size_t(w)*h);
    std::atomic<int> row=0;
    auto work=[&](){
        while(true){
            int y=row.fetch_add(1);if(y>=h)break;
            if(y%(max(1,h/10))==0){
                double tm=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
                fprintf(stderr,"Clouds %d / %d  %.2f s\n",y,h,tm);
            }
            for(int x=0;x<w;x++){
                V a(0,0,0);
                for(int s=0;s<samples;s++){
                    auto idx=(y*w+x)*samples+s;
                    float ox=(float(s)+randf(idx+42))/samples;
                    float oy=fmodf(s*.618033988f+randf(y*w+x+342),1);
                    float u=(.5f-(x+ox)/w)*2*PI,v=(.5f-(y+oy)/h)*PI;
                    V d(cosf(u)*cosf(v),sinf(u)*cosf(v),sinf(v));
                    a=a+atmosphere(d,randf(idx+50044));
                }
                out[size_t(y)*w+x]=a*(1.f/samples);
            }
        }
    };
    std::vector<std::thread> v;
    for(int i=0;i<threads;i++)v.emplace_back(work);
    for(auto& t:v)t.join();
    FILE *f=fopen(argv[5],"wb");if(!f)return 2;
    fwrite(out.data(),sizeof(V),out.size(),f);
    return fclose(f)!=0;
}
