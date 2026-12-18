// A fictitious European estuary, in kilometres. Discrete street lamps are
// projected into the lower half of an equirectangular probe before filtering.
// Generating the network in world space avoids horizon and meridian seams.
#define main clouds_main
#include "../clouds.cpp"
#undef main

namespace {
constexpr float height=10.72f;
int width;
std::vector<V> bulbs,terrain;
unsigned sequence=2527005;
float pick(float lo=0,float hi=1){return mix(lo,hi,randf(++sequence));}
struct P {
    float x,y;
    P operator+(P b) const {return {x+b.x,y+b.y};}
    P operator-(P b) const {return {x-b.x,y-b.y};}
    P operator*(float f) const {return {x*f,y*f};}
    P left() const {return {-y,x};}
    float norm() const {return x*x+y*y;}
    float length() const {return sqrtf(norm());}
};
P dir(float a) {return {cosf(a),sinf(a)};}
struct Town {P p;float size;};
std::vector<Town> hubs;
const V sodium(1,.366,.061),gold(1,.564,.174),halogen(1,.77,.478),led(.593,.827,1);
V fixture() {
    float p=pick();
    if(p<.53f)return mix(sodium,gold,p/.53f);
    if(p<.89f)return mix(gold,halogen,(p-.53f)/.36f);
    return mix(halogen,led,sstep(.89f,1,p));
}

// Positive distances are on land. The main tidal inlet narrows inland,
// then splits into two rivers. Noise roughens the banks at multiple scales.
float shore(P p) {
    float x=p.x,y=p.y;
    float base=.53f*x+2.8f*sinf(.106f*x)+1.15f*sinf(.41f*x)+
        2.8f*(n2(x*.123f,18.3f)-.5f)+.72f*(n2(x*.56f,42.7f)-.5f);
    float fork=-.72f*x-2.4f+3.1f*sinf(.141f*x)+.67f*sinf(.43f*x)+
        1.1f*(n2(x*.38f,8.2f)-.5f);
    float tide=sstep(23.f,-11.f,x);
    float rough=(n2(.32f*x,.37f*y)-.5f)*.49f+(n2(1.31f*y,1.30f*x)-.5f)*.162f+
        (n2(4.25f*x,4.27f*y)-.5f)*.065f+(n2(12.1f*y,12.4f*x)-.5f)*.029f;
    float width=.104f+(.048f+.67f*sstep(61.f,14.f,x))*n2(.175f*x,5.64f)+
        tide*(5.4f+10*n2(.055f*x,.068f*y)+rough*6.2f)+sstep(-16.f,-70.f,x)*17.f;
    float land=abs(y-base)-width;
    if(x>-8.f) {
        float estuary=.14f+2.42f*sstep(30.f,1.f,x);
        float inlet=.7f*(n2(.37f*x,.61f*y)-.5f)+.23f*(n2(.78f*x,.85f*y)-.5f);
        land=min(land,abs(y-fork)-estuary*(1+inlet));
    }
    // A rugged second coastline on the periphery, with offshore islands.
    float inland=.54f*n2(.038f*x,.031f*y)+.258f*n2(.082f*y,.087f*x)+
        .135f*n2(.194f*x,.197f*y)+.067f*n2(.44f*y,.415f*x);
    float coast=28.f*(inland-.338f)+max(0.f,51.f-p.length());
    float dx=x-51.f,dy=y-30.f;
    float peninsula=6.6f-hypotf(.55f*dx+.27f*dy,.94f*dy-.35f*dx)+6.f*(inland-.5f);
    return min(land,max(coast,peninsula))+rough;
}

void lamp(P p,V colour,float energy,bool bridge=false) {
    if(energy<=.0001f||(!bridge&&shore(p)<.005f))return;
    float r2=p.norm(),r=sqrtf(r2);
    if(r<.85f||r>192)return;
    float z=height+r2/12764.f;
    float x=(.5f-atan2f(p.y,p.x)/(2*PI))*width-.5f;
    float y=(atan2f(z,r)/(2*PI))*width-.5f;
    int a=floorf(x),b=floorf(y);
    float f=x-a,g=y-b;
    // Inverse square emitter, corrected for the lat-long projection.
    float falloff=(height*height)/(r2+z*z);
    float power=falloff*sqrtf(r2+z*z)/r;
    V flux=colour*(energy*power);
    size_t i=size_t(b)*width;
    int ix=(a+width)%width,jx=(ix+1)%width;
    bulbs[i+ix]=bulbs[i+ix]+flux*((1-f)*(1-g));
    bulbs[i+jx]=bulbs[i+jx]+flux*(f*(1-g));
    bulbs[i+width+ix]=bulbs[i+width+ix]+flux*((1-f)*g);
    bulbs[i+width+jx]=bulbs[i+width+jx]+flux*(f*g);
}

// A winding artery has a clear destination, occasional flyovers and
// stretches with very sparse lamps between the more populated sections.
void road(P p,P q,float energy,bool trunk=false) {
    P delta=q-p;
    float d=delta.length();
    if(d<.02f)return;
    P normal=delta.left()*(1.f/d);
    float bend=pick(-.119f,.119f)*d;
    float phase=pick(0,40);
    float pitch=trunk?.032f:pick(.023f,.044f);
    V colour=pick()>.26f?sodium:gold;
    int steps=std::max(2,int(d/pitch));
    int service=trunk?int(pick(94,172)):steps+1;
    auto route=[&](float f) {
        float s=f*d;
        float offset=sinf(f*PI)*(bend+
            min(d*.08f,1.24f)*(.62f*sinf(s*.75f+phase)+.29f*sinf(s*1.63f+phase*2)+
            .087f*sinf(s*3.1f+phase*.6f)+.031f*sinf(s*6.1f)));
        return p+delta*f+normal*offset;
    };
    // Reject a drowned route as a whole. Narrow crossings become bridges
    // whose lights run all the way to the opposite bank.
    if(shore(p)<.005f||shore(q)<.005f)return;
    for(int i=1;i<steps;i+=4) if(shore(route(i/float(steps)))<(trunk?-1.57f:-.55f))return;
    for(int i=0;i<steps;i++){
        float f=i/float(steps),s=f*d;
        P r=route(f);
        float level=n2(s*.43f,phase)+.23f*n2(s*1.93f,phase);
        float lights=mix(trunk?.165f:.015f,1.f,sstep(.28f,.79f,level)+
            (1-sstep(0.f,1.42f,min(s,d-s)))*(1-sstep(.28f,.79f,level)));
        float shoreDist=shore(r);
        if(shoreDist<.078f)lights=max(lights,.47f);
        float watt=lights*energy*pick(.52f,1.54f);
        if(pick()<.052f)lamp(r,pick()>.42f?halogen:V(1,.105f,.034f),watt*3,true);
        else lamp(r,colour,watt,true);
        if(trunk)lamp(r+normal*.026f,gold,watt*.49f,true);
        if(trunk&&i>0&&i%service==0&&shoreDist>.12f) {
            for(int j=0;j<20;j++) {
                P loop=r+dir(j*PI*.1f)*.101f;
                lamp(loop,colour,watt*.79f);
            }
            lamp(r+normal*.11f,led,watt*3.6f);
        }
    }
}

void district(P p,float angle,float radius,float activity) {
    P u=dir(angle),v=u.left();
    float sx=radius*pick(.68f,1.34f),sy=radius*pick(.6f,1.18f);
    float spacing=pick(.067f,.153f),pitch=pick(.019f,.044f);
    float turn=pick(-.31f,.31f),phase=pick(0,17);
    bool works=pick()<.097f;
    V street=works?mix(halogen,led,pick()):fixture();
    float energy=pick(.041f,.163f)*activity*(works?1.32f:1.f);
    auto point=[&](float x,float y) {
        float a=x+.034f*sinf(4.4f*y+phase)+turn*y;
        float b=y+.055f*sinf(4.6f*x+phase*.71f);
        return p+u*a+v*b;
    };
    for(int i=0;i<2;++i) {
        float half=i?sx:sy,reach=i?sy:sx;
        if(i)spacing*=pick(1.17f,2.38f);
        for(float t=-half;t<half;t+=spacing) {
            float outer=reach*sqrtf(max(0.f,1-.75f*t*t/(half*half)));
            float range=outer*pick(.70f,1.03f);
            V tint=mix(street,fixture(),pick(0,.27f));
            float exposure=energy*pick(.46f,1.61f);
            for(float s=-range;s<range;s+=pitch) {
                if(pick()<.165f)continue;
                P r=i?point(t,s):point(s,t);
                float population=sstep(.19f,.60f,n2(r.x*2.7f,r.y*2.7f));
                if(pick()>population+.14f)continue;
                float watts=exposure*pick(.24f,1.42f);
                lamp(r,tint,watts);
                if(pick()<.29f)lamp(r+P{pick(-.033f,.033f),pick(-.033f,.033f)},fixture(),watts*pick(.14f,1.3f));
                if(pick()<.021f)lamp(r,works?led:fixture(),watts*pick(2.4f,11.4f));
            }
        }
    }
    if(works) {
        for(int i=0;i<5;i++)for(int j=0;j<4;j++)
            lamp(point(.039f*(i-2),.043f*(j-1)),led,activity*pick(.011f,.45f));
    }
}

void build_town(Town town) {
    float size=town.size,pattern=pick(0,PI),stretch=pick(.57f,.98f);
    P p=town.p;
    float extent=size*.65f;
    int spokes=int(.82f+sqrtf(size)*2.1f);
    for(int i=0;i<spokes;i++) {
        float a=pattern+(i+pick(-.34f,.34f))*2*PI/spokes;
        P offset=dir(a)*(size*pick(.58f,1.07f));
        P end=p+offset;
        road(p+dir(pick(0,2*PI))*(pick(.03f,.23f)*size),end,pick(.081f,.29f));
        district(end,a+pick(-.44f,.44f),min(size*.28f,pick(.16f,.48f)),pick(.31f,.78f));
    }
    if(size>4.1f&&pick()>.48f) {
        float scale=pick(.42f,.83f);
        for(int i=0;i<2160;++i){
            float a=i*PI/1080;
            float radius=size*scale*(1+.088f*sinf(3*a+pattern)+.072f*sinf(5*a)+.035f*sinf(11*a+pattern));
            P r=p+dir(a)*(radius*(.927f+.136f*sinf(a*2)));
            float light=sstep(.31f,.68f,n2(.29f*r.x,.32f*r.y));
            lamp(r,sodium,(.002f+.028f*light)*size*pick(.17f,1.39f));
        }
    }
    int districts=int(1+size*size*7.26f);
    for(int i=0;i<districts;i++) {
        float f=powf(pick(),.619f),a=pick(0,2*PI);
        P axis=dir(pattern);
        P c=p+(axis*cosf(a)+axis.left()*(sinf(a)*stretch))*(f*size);
        float density=n2(c.x*.58f,c.y*.58f)+.27f*n2(c.y*.77f,c.x*.81f);
        if(f>.21f&&density<.255f+f*.177f)continue;
        float activity=(1.11f-.63f*f)*pick(.43f,1.38f);
        float az=pattern+.73f*(n2(c.x*.56f,c.y*.6f)-.5f)+pick(-.10f,.10f);
        if(pick()<.22f)az=a;
        district(c,az,min(pick(.21f,.54f),extent),activity);
    }
    // A few very bright sources, e.g. floodlit loading yards and sports fields.
    for(int i=0;i<size*size*1.52f;i++) {
        P c=p+dir(pick(0,2*PI))*(pick(.14f,.82f)*size);
        V lampTint=pick()>.093f?mix(halogen,led,pick()):V(1.f,.129f,.06f);
        P axis=dir(pattern)*.05f;
        for(int k=0;k<4;k++)
            lamp(c+axis*(k&1?1:-1)+axis.left()*(k&2?.64f:-.64f),lampTint,pick(.18f,1.28f));
    }
}

// A pair of lit runways in the open space north of the industrial port.
// Use the same metre-scale lamps as the city, with distinct apron lighting.
void airport() {
    P centre{12.8f,-19.45f},axis=dir(1.05f),side=axis.left();
    V green(.17f,1.f,.46f),blue(.074f,.32f,1.f),red(1,.052f,.015f);
    auto point=[&](float x,float y){return centre+axis*x+side*y;};
    for(float sign:{-1.f,1.f}) {
        float offset=sign*.716f,shift=.37f*sign;
        float half=sign>0?1.86f:1.68f;
        for(int i=0;i<int(half/.015f);i++){
            float s=i*.03f-half;
            V edge=abs(s)>half-.57f?gold:led;
            if(i%2==0)for(float t:{-.033f,.033f})
                lamp(point(s+shift,offset+t),edge,.121f);
            lamp(point(s+shift,offset),s>half-.3f?red:halogen,.107f);
            lamp(point(s+shift,offset-sign*.182f),blue,.12f);
            if(i%21==6)for(int j=0;j<7;j++)
                lamp(point(s+shift+j*.009f,offset-sign*(.043f+j*.022f)),green,.057f);
        }
        for(float end:{-1.f,1.f}) {
            float tip=shift+half*end;
            for(int i=-3;i<=3;i++)
                lamp(point(tip,offset+i*.014f),end>0?red:green,.246f);
            for(int i=1;i<=27;i++)
                lamp(point(tip+end*i*.03f,offset),halogen,(i%7==0?.372f:.068f));
        }
    }
    for(int gate=0;gate<4;gate++){
        float x=-.65f+.335f*gate;
        for(int j=-5;j<=5;j++){
            P p=point(x+.016f*abs(j),j*.054f);
            float e=gate==1||gate==2?.91f:.49f;
            lamp(p,halogen,pick(.091f,.36f)*e);
            if(pick()<.86f)lamp(p+axis*.066f,led,pick(.12f,.64f)*e);
            if(pick()<.86f)lamp(p-axis*.066f,led,pick(.12f,.64f)*e);
        }
    }
    for(int i=0;i<36;i++)lamp(point(.73f-i*.04f,.035f),halogen,pick(.04f,.29f));
    for(int i=0;i<5;i++)for(int j=0;j<13;j++)
        lamp(point(.75f+i*.052f,j*.047f-.23f),gold,pick(.044f,.19f));
    auto access=[&](P exit,P junction) {
        float best=1e6f;
        P target{};
        for(auto town:hubs)if(shore(town.p)>.04f&&(town.p-junction).norm()<best) {
            target=town.p;best=(target-junction).norm();
        }
        road(exit,target,.17f);
        district(target,1.08f,.42f,.48f);
    };
    access(point(.94f,.03f),{8.97f,-14.91f});
    access(point(-1.41f,-.2f),{16.13f,-15.08f});
    for(int j=0;j<14;j++) {
        P q=point(pick(-1.84f,1.96f),pick()>.52f?pick(.95f,1.8f):pick(-1.76f,-1.03f));
        district(q,1.05f,pick(.105f,.34f),pick(.09f,.48f));
    }
    district(point(-1.42f,-.07f),1.04f,.36f,.54f);
}

// Waterfront lamps sit on the actual bank. Ferries and small ships carry
// only a few lights, keeping plenty of open water beneath the viewer.
void waterfront() {
    for(float bank:{-1.f,1.f})for(int i=0;i<1080;i++){
        float x=-25.f+i*.038f;
        float t=n2(x*.31f,bank*19.73f)+.29f*n2(x*.98f,bank*42.1f);
        if(t<.55f||pick()<.14f)continue;
        float centre=.53f*x+2.8f*sinf(.106f*x)+1.15f*sinf(.41f*x);
        if(shore({x,centre})>0)continue;
        float lo=0,hi=31;
        for(int j=0;j<13;j++){
            float mid=(lo+hi)*.5f;
            if(shore({x,centre+bank*mid})>0)hi=mid;
            else lo=mid;
        }
        P p{x,centre+bank*(hi+.083f)};
        float watt=sstep(.54f,.85f,t)*pick(.024f,.15f);
        lamp(p,gold,watt);
        if(pick()<.13f)district(p+P{.045f,.18f*bank},.48f,pick(.07f,.29f),pick(.16f,.56f));
        if(t>.73f&&pick()<.032f) {
            for(int k=0;k<11;k++)lamp(p+P{.012f*k,-.031f*k*bank},k==10?led:gold,.139f,true);
        }
    }
    for(int i=0;i<79;i++) {
        float x=pick(-47.f,10.f);
        P p{x,.53f*x+pick(-9.f,9.f)};
        if(shore(p)>-.58f||p.norm()<10.f)continue;
        P bearing=dir(pick(.21f,.67f));
        float e=pick(.036f,.38f);
        lamp(p,halogen,e,true);
        lamp(p+bearing*.026f,gold,e*.42f,true);
        lamp(p-bearing*.072f,halogen,e*.24f,true);
        if(pick()<.54f)lamp(p-bearing*.093f,V(1,.042f,.013f),e*.4f,true);
    }
}

void populate() {
    hubs={
        {{32.5f,18.9f},7.65f},{{39.f,27.f},3.5f},{{25.f,17.f},2.1f},{{48.f,17.4f},4.06f},
        {{63.7f,53.f},7.31f},{{70.f,31.f},4.33f},{{85.f,63.f},5.28f},{{107.f,70.f},8.42f},
        {{41.7f,-32.8f},9.5f},{{36.f,-21.5f},3.61f},{{28.f,-22.f},4.6f},{{29.f,-31.6f},2.6f},
        {{62.f,-29.f},7.4f},{{77.f,-52.f},5.97f},{{88.f,-45.f},7.4f},{{114.f,-69.f},6.6f},
        {{21.f,-8.f},2.8f},{{17.f,2.2f},1.56f},{{8.7f,16.9f},3.53f},{{-7.6f,23.7f},7.26f},
        {{-25.f,18.5f},6.2f},{{-33.f,9.f},2.06f},{{-46.f,-1.f},4.89f},{{-60.f,-18.f},4.1f},
        {{-14.4f,-33.5f},4.07f},{{3.4f,-33.1f},5.37f},{{12.7f,-43.1f},2.42f},
        {{-19.f,-43.3f},3.48f},{{-43.f,-58.1f},7.51f},{{-79.f,-107.f},9.46f}
    };
    auto scatter=[](float radius,int tries,float near,float far) {
        for(int j=0;j<tries;j++) {
            P p=dir(pick(-PI,PI))*(radius*sqrtf(pick()));
            float size=pick(near,far);
            if(shore(p)<.03f||n2(p.x*.027f,p.y*.031f)<.228f)continue;
            bool room=true;
            for(auto&h:hubs)if((h.p-p).length()<(h.size+size)*.98f+near*.87f) {room=false;break;}
            if(room)hubs.push_back({p,size});
        }
    };
    scatter(154,165,3.54f,8.12f);
    int metro=int(hubs.size());
    scatter(130,470,1.14f,3.18f);
    int towns=int(hubs.size());
    scatter(95,2420,.18f,.89f);
    // Each level uses a Gabriel neighbourhood so local routes join up
    // without an all-to-all mesh, with through routes between major towns.
    auto connect=[](int count,int first,float limit,float watts,bool motorway) {
        for(int j=first;j<count;j++)for(int i=0;i<j;i++) {
            P a=hubs[i].p,b=hubs[j].p,mid=(a+b)*.5f;
            float dd=(b-a).norm();
            if(dd>limit*limit||dd<.15f)continue;
            bool clear=true;
            for(int k=0;k<count;k++) {
                if(k!=i&&k!=j&&(mid-hubs[k].p).norm()<dd*.247f) {clear=false;break;}
            }
            if(!clear)continue;
            for(int k=1;k<11;k++)if(shore(a+(b-a)*(.09f*k))<(motorway?-1.4f:-.49f)) {clear=false;break;}
            if(!clear)continue;
            road(a,b,watts*pick(.49f,1.43f),motorway);
        }
    };
    connect(metro,0,45.f,.291f,true);
    connect(towns,metro,19.f,.141f,false);
    connect(int(hubs.size()),towns,7.44f,.049f,false);
    for(auto h:hubs)build_town(h);
    const Town delta[]={{{45.2f,30.23f},4.12f},{{53.13f,28.10f},4.6f},{{62.5f,36.75f},5.27f}};
    for(auto h:delta) {
        build_town(h);
        float best=1e6f;
        P target{};
        for(auto other:hubs)if(other.size>3&&shore(other.p)>0&&(other.p-h.p).norm()<best) {
            target=other.p;best=(target-h.p).norm();
        }
        road(h.p,target,.24f,true);
    }
    road({46.f,30.2f},{53.13f,28.1f},.168f);
    road({53.13f,28.1f},{62.5f,36.75f},.119f);
    airport();
    waterfront();
    fprintf(stderr,"%zu settlements, including %d major towns\n",hubs.size()+3,metro);
}

void base_layer() {
    const V moon=V(-.734f,-.550f,.389f).unit();
    for(int y=0;y<width/4;y++) {
        float alt=(y+.5f)*2*PI/width;
        float t=groundDistance(-sinf(alt),height);
        if(t>299)continue;
        for(int x=0;x<width;x++) {
            float az=(.5f-(x+.5f)/width)*2*PI;
            P xy=dir(az)*(cosf(alt)*t);
            float wet=sstep(.012f,-.012f,shore(xy));
            float detail=n2(xy.x*1.11f,xy.y*1.38f)+.48f*n2(xy.y*3.65f,xy.x*3.4f);
            float shadow=coverage(xy.x+moon.x*6.f,xy.y+moon.y*6.f);
            V ground=V(.00087f,.00179f,.0036f)*(.47f+.58f*detail)*(1-.68f*shadow);
            float longitudinal=alt-asinf(moon.z);
            float lateral=sinf((az-atan2f(moon.y,moon.x))*.5f)*2;
            float cross=lateral*9.f,along=longitudinal*4.2f;
            float waves=.54f*n2(cross*2.7f,along*29.f)+.46f*n2(cross*7.f,along*81.f);
            float ripples=randf(pointKey(x,y,115));
            float near=expf(-cross*cross*2.54f-along*along*.94f);
            float sheen=near*(.002f+.0053f*detail+.044f*powf(ripples,4)*(.26f+1.24f*waves));
            sheen+=.017f*expf(-cross*cross*11.f-along*along*8.f)*(.49f+.66f*waves);
            float fresnel=expf(-5.4f*sinf(alt));
            V water=V(.00058f,.00156f,.0034f)*(1.f+fresnel*(2.f+waves))+
                V(.58f,.76f,1.f)*(sheen*(1-.83f*shadow));
            terrain[y*width+x]=mix(ground,water,wet);
        }
    }
}
}
int main(int argc,char**argv){
    if(argc!=3)return 1;
    width=atoi(argv[1]);
    if(width<1024||width>16384||width%4!=0)return 1;
    scenario=2;
    setup();
    bulbs.resize(width*width/4);
    terrain.resize(bulbs.size());
    std::thread land(base_layer);
    populate();
    land.join();
    FILE *f=fopen(argv[2],"wb");
    if(!f)return 2;
    if(fwrite(terrain.data(),sizeof(V),terrain.size(),f)!=terrain.size())return 3;
    if(fwrite(bulbs.data(),sizeof(V),bulbs.size(),f)!=bulbs.size())return 3;
    return fclose(f)!=0;
}
