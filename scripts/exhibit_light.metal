#include <metal_stdlib>
#include <metal_raytracing>
using namespace metal;
using namespace raytracing;

using Scene=primitive_acceleration_structure;
struct Vertex { packed_float3 p; uint finish; };
struct Paint { float4 base,glow; };
struct Lamp { float4 p,x,y,z,flux; };
struct Rig { float4 sun,solar,env,options; };
struct Work { uint start,samples,area,bounces; };
// Lambert-convolved second order SH for irradiance and unobstructed sky.
// The source visibility for sharp highlights stays separate from either.
struct Probe { float4 mean,first,second,third,fourth,fifth,sixth; };
constant float3 luma=float3(.2126,.7152,.0722);
constant float invPi=1.f/M_PI_F;
constant float eps=.00025f;
constexpr sampler skyfilter(s_address::repeat,t_address::clamp_to_edge,filter::linear);
inline float rand01(thread uint& state){
    state=state*747796405u+2891336453u;
    uint w=((state>>((state>>28)+4))^state)*277803737u;
    return float((w>>22)^w)*2.3283064365e-10f;
}
inline float3 orient(float3 n,float radius,thread uint& state){
    float3 x=normalize(cross(n,abs(n.z)<.88f?float3(0,0,1):float3(1,0,0)));
    float phi=2*M_PI_F*rand01(state),r=rand01(state)*radius*radius;
    return sqrt(1.f-r)*n+sqrt(r)*(cos(phi)*x+sin(phi)*cross(n,x));
}
inline float3 sky(float3 d,texture2d<float> env,constant Rig& rig){
    float2 uv=float2(.5f-(atan2(d.y,d.x)+rig.env.x)*(.5f*invPi),acos(clamp(d.z,-1.f,1.f))*invPi);
    float3 L=env.sample(skyfilter,uv).rgb*rig.env.y;
    if(rig.env.z>0.f&&d.z<0.f)L=float3(.66f,.745f,.83f)*rig.env.y;
    return L;
}
inline bool clear(Scene scene,float3 p,float3 d,float limit){
    intersector<triangle_data> hit;
    hit.assume_geometry_type(geometry_type::triangle);
    hit.accept_any_intersection(true);
    return hit.intersect(ray(p,d,eps,max(2*eps,limit)),scene).type==intersection_type::none;
}
inline void project(thread Probe& o,float3 d,float3 L,float unblocked){
    float m=dot(L,luma);
    float4 q=float4(3.75f*d.xyz*d.yzx,.9375f*(d.x*d.x-d.y*d.y));
    float zz=.3125f*(3.f*d.z*d.z-1.f);
    o.mean+=float4(L,unblocked);
    o.first.xyz+=2.f*d*m;
    o.second+=q*m;
    o.third+=float4(zz*m,2.f*d*unblocked);
    o.fourth+=q*unblocked;
    o.fifth.x+=zz*unblocked;
}
// Return solid-angle weighted radiance / 4pi, before occlusion.
inline float3 lamp(float3 p,device const Lamp& l,float2 uv,thread float3& d,thread float& r){
    float2 u=uv-.5f;
    if(l.p.w>0.f)u=.5f*sqrt(uv.x)*float2(cos(2*M_PI_F*uv.y),sin(2*M_PI_F*uv.y));
    float3 delta=l.p.xyz+l.x.xyz*u.x+l.y.xyz*u.y-p;
    r=max(.0001f,length(delta));d=delta/r;
    float c=dot(d,l.z.xyz);
    float w=saturate(c-l.x.w*sqrt(saturate(1.f-c*c)))*l.y.w;
    return l.flux.rgb*(.25f*invPi*invPi*w/max(.0003f,r*r));
}
inline float3 sampleLamp(Scene scene,float3 p,float3 n,device const Lamp& light,thread uint& seed){
    float3 w;float r;
    float3 L=lamp(p,light,float2(rand01(seed),rand01(seed)),w,r);
    float k=dot(w,n);
    return k<=0.f||L.x<=0.f||!clear(scene,p,w,r)?float3(0.f):L*(4.f*k);
}
// Hit a real softbox on a glossy secondary ray. Its angular size and colour
// come from the same emitting surface as the primary direct-light samples.
inline float3 glossyLamps(float3 p,float3 dir,float limit,device const Lamp* lights,uint count){
    float3 L=0.f;
    for(uint i=0;i<count;i++){
        device const Lamp& l=lights[i];
        float f=dot(dir,l.z.xyz);
        if(f<=0)continue;
        float3 v=l.p.xyz-p;
        float t=dot(v,l.z.xyz)/f;
        if(t<=0||t>=limit)continue;
        float3 q=dir*t-v;
        if(abs(dot(q,l.x.xyz))<.5f*length_squared(l.x.xyz)&&abs(dot(q,l.y.xyz))<.5f*length_squared(l.y.xyz))
            L+=l.flux.rgb*l.flux.w;
    }
    return L;
}
// Shared transport for diffuse fields and the individual rays of a
// GGX-filtered surface capture. Only the latter see softboxes directly.
inline float3 radiance(Scene scene,device const Vertex* v,device const uint* ix,
    constant Rig& rig,device const Lamp* lights,device const Paint* paint,
    constant Work& work,texture2d<float> env,thread const uint* local,
    thread const float* scores,uint main,uint total,float3 p,float3 d,bool glossy,
    thread uint& seed,thread float& escape){
    intersector<triangle_data> gather;
    gather.assume_geometry_type(geometry_type::triangle);
    float3 L=0.f,gain=1.f;
    for(uint j=0;j<=work.bounces;j++){
        auto h=gather.intersect(ray(p,d,eps,140.f),scene);
        bool miss=h.type==intersection_type::none;
        if(glossy)L+=gain*glossyLamps(p,d,miss?140.f:h.distance,lights,main);
        if(miss){
            if(j==0)escape=1.f;
            L+=gain*sky(d,env,rig);break;
        }
        uint k=h.primitive_id*3;
        Vertex a=v[ix[k]],b=v[ix[k+1]],c=v[ix[k+2]];
        device const Paint& f=paint[a.finish];
        L+=gain*f.glow.rgb;
        if(j==work.bounces)break;
        float3 n=cross(float3(b.p)-float3(a.p),float3(c.p)-float3(a.p));
        if(length_squared(n)<1.e-24f)break;
        n=normalize(n);
        if(dot(d,n)>0.f)n=-n;
        p+=d*h.distance+1.25f*eps*n;
        float metal=f.glow.a;
        float3 diffuse=.953f*(1.f-metal)*f.base.rgb;
        float3 fresnel=mix(mix(float3(.04f),f.base.rgb,metal),float3(1),powr(saturate(1.f+dot(n,d)),5.f));
        float prob=clamp(dot(fresnel,luma)/max(.001f,dot(fresnel+diffuse,luma)),.036f,.99f);
        if(metal<.99f){
            uint choice=min(main-1,uint(rand01(seed)*main));
            float3 e=sampleLamp(scene,p,n,lights[choice],seed)*main;
            if(total>main){
                uint a=min(3u,uint(rand01(seed)*4.f));
                if(scores[a]>.015f)e+=sampleLamp(scene,p,n,lights[local[a]],seed)*4.f;
            }
            float cosine=dot(n,rig.sun.xyz);
            if(cosine>0.f&&clear(scene,p,rig.sun.xyz,140.f))e+=rig.solar.rgb*(cosine*invPi);
            L+=gain*diffuse*e;
        }
        glossy=rand01(seed)<prob;
        if(glossy){
            gain*=fresnel/prob;
            d=orient(reflect(d,n),f.base.w*f.base.w,seed);
            if(dot(n,d)<0.f)d=reflect(d,n);
        }else{
            gain*=diffuse/(1.f-prob);
            d=orient(n,1.f,seed);
        }
        if(dot(gain,luma)<.01f)break;
    }
    return L;
}
kernel void bake(Scene scene [[buffer(0)]],device const Vertex* v [[buffer(1)]],device const uint* ix [[buffer(2)]],
                 device const float4* points [[buffer(3)]],device Probe* out [[buffer(4)]],
                 constant Rig& rig [[buffer(5)]],device const Lamp* lights [[buffer(6)]],
                 device const Paint* paint [[buffer(7)]],constant Work& work [[buffer(8)]],
                 texture2d<float> env [[texture(0)]],uint id [[thread_position_in_grid]]){
    id+=work.start;
    float3 point=points[id].xyz;
    uint seed=id*7867u+106765u;
    uint main=uint(rig.options.x),total=uint(rig.options.y);
    // Keep nearest auxiliary luminaires separate from the large studio
    // sources. Most cabin strips are irrelevant far from the bulkhead.
    uint local[4]={};float scores[4]={};
    for(uint i=main;i<total;i++){
        device const Lamp& l=lights[i];
        float3 delta=l.p.xyz-point;
        float score=dot(l.flux.rgb,luma)*smoothstep(-.55f,.34f,dot(delta,l.z.xyz))/(.2f+length_squared(delta));
        uint k=0;
        for(uint j=1;j<4;j++)if(scores[j]<scores[k])k=j;
        if(score>scores[k]){scores[k]=score;local[k]=i;}
    }
    Probe o={};
    float jitter=rand01(seed),phase=rand01(seed);
    float inv=1.f/work.samples;
    for(uint i=0;i<work.samples;i++){
        float z=1.f-2.f*(i+jitter)*inv;
        float phi=2.f*M_PI_F*fract(phase+i*.61803398875f);
        float3 D=float3(float2(cos(phi),sin(phi))*sqrt(saturate(1.f-z*z)),z);
        float escape=0.f;
        float3 L=radiance(scene,v,ix,rig,lights,paint,work,env,local,scores,main,total,point,D,false,seed,escape);
        if(!escape){
            L*=min(1.f,8.f/max(.0001f,dot(L,luma)));
            o.first.w+=dot(L,luma)*inv;
        }
        project(o,D,L*inv,escape*inv);
    }
    if(rig.solar.x>0){
        for(uint k=0;k<work.area;k++){
            float3 d=orient(rig.sun.xyz,rig.sun.w,seed);
            if(clear(scene,point,d,140.f))o.fifth.y+=1.f/work.area;
        }
    }
    for(uint j=0;j<main+4;j++){
        bool aux=j>=main;
        if(aux&&scores[j-main]<.015f)continue;
        device const Lamp& l=lights[aux?local[j-main]:j];
        float open=0.f,full=0.f;
        uint samples=aux?max(12u,work.area/2):work.area;
        for(uint k=0;k<samples;k++){
            float2 uv=float2((k+.5f)/samples,fract((k+.5f)*.61803398875f));
            float3 d;float r;
            float3 L=lamp(point,l,uv,d,r);
            if(L.x<=0.f)continue;
            full+=L.x;
            if(clear(scene,point,d,r)){
                open+=L.x;
                project(o,d,L/float(samples),0.f);
            }
        }
        if(aux)continue;
        // Two separate banks in the moving gear study light nose and mains.
        if(main>6u&&(j>=5)!=(point.x>17.f))continue;
        uint slot=main>6?j%5:j;
        float vis=full>.000001f?open/full:0.f;
        if(slot<2)o.fifth[slot+2]=vis;
        else o.sixth[slot-2]=vis;
    }
    out[id]=o;
}
