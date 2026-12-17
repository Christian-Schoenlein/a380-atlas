#include <metal_stdlib>
#include <metal_raytracing>
using namespace metal;
using namespace raytracing;

struct Vertex { packed_float3 p; uchar4 base; };
struct Lamp { float4 p,x,y,z,flux; };
struct Rig { float4 sun,solar,env; Lamp areas[2]; };
struct Probe { float4 mean,x,y,z,q; };
struct Sample { float4 direction,radiance; };
struct Work { uint start,samples,areaSamples,bounces; };
constant float3 luma=float3(.2126,.7152,.0722);
constant float invPi=1.f/M_PI_F;
constexpr sampler skyfilter(s_address::repeat,t_address::clamp_to_edge,filter::linear);
constexpr sampler groundfilter(address::clamp_to_edge,filter::linear);
inline float rand01(thread uint& state){
    state=state*747796405u+2891336453u;
    uint w=((state>>((state>>28)+4))^state)*277803737u;
    return float((w>>22)^w)*2.3283064365e-10f;
}
inline float3 hemisphere(float3 n,thread uint& state){
    float3 x=normalize(cross(n,abs(n.z)<.88f?float3(0,0,1):float3(1,0,0)));
    float3 y=cross(n,x);
    float phi=2*M_PI_F*rand01(state),r=rand01(state);
    return sqrt(1.f-r)*n+sqrt(r)*(cos(phi)*x+sin(phi)*y);
}
inline float3 worldLight(float3 d,texture2d<float> sky,constant Rig& rig){
    float2 uv=float2(.5f-(atan2(d.y,d.x)+rig.env.x)*(.5f*invPi),acos(clamp(d.z,-1.f,1.f))*invPi);
    return sky.sample(skyfilter,uv).rgb*rig.env.y;
}
// Directions are uniform on the sphere. The first 9 real SH basis terms
// include the Lambert convolution and 1/pi. Keep RGB through first order,
// and a luminance-only second order to fit all 17 terms in five texels.
inline void add(thread Probe& p,float3 d,float3 L){
    float g=dot(L,luma);
    p.mean.xyz+=L;
    p.x+=float4(L*(2*d.x),g*3.75f*d.x*d.y);
    p.y+=float4(L*(2*d.y),g*3.75f*d.y*d.z);
    p.z+=float4(L*(2*d.z),g*3.75f*d.z*d.x);
    p.q.xy+=g*float2(.9375f*(d.x*d.x-d.y*d.y),.3125f*(3*d.z*d.z-1));
}
inline bool clear(primitive_acceleration_structure geometry,float3 p,float3 d,float limit){
    intersector<triangle_data> hit;
    hit.assume_geometry_type(geometry_type::triangle);
    hit.accept_any_intersection(true);
    return hit.intersect(ray(p,d,.0005f,limit),geometry).type==intersection_type::none;
}
// Uniform sampled rectangular emitter. flux is total radiant power in W.
// This returns L*cos(thetaLight)*area/(4*pi*r^2), for spherical projection.
inline float3 lamp(primitive_acceleration_structure geometry,float3 p,constant Lamp& light,float2 uv,thread float3& d){
    float3 delta=light.p.xyz+light.x.xyz*uv.x+light.y.xyz*uv.y-p;
    float r=length(delta);
    d=delta/r;
    float facing=dot(d,light.z.xyz);
    if(facing<=0||!clear(geometry,p,d,r))return 0;
    return light.flux.rgb*(.25f*invPi*invPi*facing/(r*r));
}
kernel void bake(primitive_acceleration_structure scene [[buffer(0)]],
                 device const Vertex* vertices [[buffer(1)]],
                 device const uint* indices [[buffer(2)]],
                 device const float4* points [[buffer(3)]],
                 device Probe* output [[buffer(4)]],
                 constant Rig& rig [[buffer(5)]],
                 device const Sample* samples [[buffer(6)]],
                 constant Work& work [[buffer(7)]],
                 texture2d<float> sky [[texture(0)]],
                 texture2d<float> apron [[texture(1)]],
                 uint id [[thread_position_in_grid]]){
    id+=work.start;
    float3 point=points[id].xyz;
    intersector<triangle_data> hit;
    hit.assume_geometry_type(geometry_type::triangle);
    Probe out={};
    uint state=id+106765u;
    for(uint i=0;i<work.samples;i++){
        float3 D=samples[i].direction.xyz;
        float3 d=D,p=point,L=0.f,gain=1.f;
        for(uint depth=0;depth<=work.bounces;depth++){
            float ground=rig.env.z>0&&d.z<0?max(0.f,-p.z/d.z):1.e5f;
            auto h=hit.intersect(ray(p,d,.0005f,max(.00051f,ground)),scene);
            if(!depth){
                out.mean.w+=h.type==intersection_type::none?1.f:0.f;
                out.q.z+=min(1.f,(h.type==intersection_type::none?ground:h.distance)/12.f);
            }
            if(h.type==intersection_type::none){
                if(ground<1.e5f){
                    float2 xy=p.xy+ground*d.xy;
                    float2 uv=(xy-float2(36,0))/160.f+.5f;
                    L+=gain*apron.sample(groundfilter,uv).rgb;
                }else L+=gain*(depth?worldLight(d,sky,rig):samples[i].radiance.rgb);
                break;
            }
            if(depth==work.bounces)break;
            uint base=h.primitive_id*3;
            Vertex a=vertices[indices[base]],b=vertices[indices[base+1]],c=vertices[indices[base+2]];
            float3 n=cross(float3(b.p)-float3(a.p),float3(c.p)-float3(a.p));
            if(length_squared(n)<1.e-24f)break;
            n=normalize(n);
            if(dot(d,n)>0)n=-n;
            p+=d*h.distance+n*.002f;
            gain*=float3(a.base.rgb)*(1.f/255.f);
            if(max3(gain.r,gain.g,gain.b)<.008f)break;
            float facing=dot(n,rig.sun.xyz);
            if(facing>0&&clear(scene,p,rig.sun.xyz,150.f))L+=gain*rig.solar.rgb*(invPi*facing);
            if(rig.env.z>0){
                for(uint j=0;j<2;j++){
                    float3 wi;
                    float2 xi=float2(rand01(state),rand01(state))-.5f;
                    float3 a=lamp(scene,p,rig.areas[j],xi,wi);
                    L+=gain*a*(4.f*max(0.f,dot(n,wi)));
                }
            }
            d=hemisphere(n,state);
        }
        add(out,D,L);
    }
    if(rig.env.z>0){
        for(uint j=0;j<2;j++)for(uint k=0;k<work.areaSamples;k++){
            float2 xi=float2((k+.5f)/float(work.areaSamples),fract((k+.5f)*.61803398875f))-.5f;
            float3 wi;
            float3 L=lamp(scene,point,rig.areas[j],xi,wi);
            add(out,wi,L*(float(work.samples)/work.areaSamples));
        }
    }
    float inv=1.f/work.samples;
    out.mean*=inv;out.x*=inv;out.y*=inv;out.z*=inv;out.q*=inv;
    output[id]=out;
}
