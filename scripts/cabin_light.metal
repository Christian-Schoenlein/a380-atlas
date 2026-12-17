#include <metal_stdlib>
#include <metal_raytracing>
using namespace metal;
using namespace raytracing;

// Geometry uses the same metre frame as the editable scene. Each material can
// choose a different texture and emissive artwork in the night installation.
struct Vertex { packed_float3 p; uint finish; float2 uv; };
struct Finish { float4 pigment,day,night,optics; };
struct Lamp { float4 p,x,y,z,power,cone; };
struct Rig { float4 sun,solar,dome,grid,lower,land,options,extra; };
struct Candidate { float id,mass,cumulative,pdf; };
struct Site { float4 p,n; };
struct Record { float4 mean,x,y,z,l2; };
struct Work { uint first,samples,depth,direct,kind,total,reserved[2]; };
constant float3 luminance=float3(.2126f,.7152f,.0722f);
constant float invPi=1.f/M_PI_F;
constant float epsilon=.00021f;
constant uint count=24;
constexpr sampler skyfilter(s_address::repeat,t_address::clamp_to_edge,filter::linear);
constexpr sampler repeatfilter(address::repeat,filter::linear);
using Scene=primitive_acceleration_structure;
using Hit=intersector<triangle_data>;

inline float max3(float3 x){return max(x.x,max(x.y,x.z));}
inline float nextSample(thread uint& seed){
    seed=seed*747796405u+2891336453u;
    uint s=((seed>>((seed>>28u)+4u))^seed)*277803737u;
    return float((s>>22u)^s)*2.3283064365386963e-10f;
}
inline float2 disk(float u,float v){
    float a=2*M_PI_F*v;
    return sqrt(u)*float2(cos(a),sin(a));
}
inline float3 orient(float3 n,float2 sample){
    float3 t=normalize(cross(n,abs(n.z)<.87f?float3(0,0,1):float3(0,1,0)));
    return n*sqrt(max(0.f,1.f-dot(sample,sample)))+t*sample.x+cross(n,t)*sample.y;
}
inline float3 sky(float3 d,texture2d<float> env,constant Rig& rig){
    float2 uv=float2(.5f-(atan2(d.y,d.x)+rig.dome.x)*(.5f*invPi),acos(clamp(d.z,-1.f,1.f))*invPi);
    float3 ambient=env.sample(skyfilter,uv).rgb*rig.dome.y;
    float horizon=smoothstep(.0f,.207f,-d.z)*rig.dome.w;
    return mix(ambient,rig.land.xyz,horizon);
}
inline uint cell(float3 p,constant Rig& rig){
    uint3 g=uint3(clamp(floor((p-rig.lower.xyz)*rig.lower.w),0.f,rig.grid.xyz-1.f));
    return count*((g.z*uint(rig.grid.y)+g.y)*uint(rig.grid.x)+g.x);
}
inline float3 triangleNormal(device const Vertex* v,uint a,uint b,uint c){
    float3 n=cross(float3(v[b].p)-float3(v[a].p),float3(v[c].p)-float3(v[a].p));
    return n*rsqrt(max(dot(n,n),1.e-30f));
}
inline float3 transmission(float facing,float factor){
    // Layer-weight facing, plus the blue tint of the original acrylic.
    return float3(.85f,.94f,.98f)*(factor*pow(saturate(facing),.64f));
}
inline float3 sunVisibility(Scene scene,device const Vertex* v,device const uint* indices,
                           device const Finish* palette,float3 p,float3 direction){
    Hit query;query.assume_geometry_type(geometry_type::triangle);
    float3 gain=1.f;
    for(uint i=0;i<8;i++){
        auto hit=query.intersect(ray(p,direction,epsilon,160.f),scene);
        if(hit.type==intersection_type::none)return gain;
        uint off=hit.primitive_id*3u,a=indices[off];
        float tr=palette[v[a].finish].optics.z;
        if(tr<=0)return 0.f;
        float3 n=triangleNormal(v,a,indices[off+1],indices[off+2]);
        gain*=transmission(abs(dot(n,direction)),tr);
        p+=direction*(hit.distance+epsilon);
    }
    return 0.f;
}
inline bool visible(Scene scene,float3 p,float3 d,float distance){
    Hit blocker;blocker.assume_geometry_type(geometry_type::triangle);
    blocker.accept_any_intersection(true);
    return blocker.intersect(ray(p,d,epsilon,max(.00025f,distance-.0005f)),scene).type==intersection_type::none;
}

// Power is radiant flux at the source. Return the angular integral divided
// by 4 pi. The option to sample the actual source surface matters close to
// a 3-metre ceiling strip or a compact adjustable reading lamp.
inline float3 direct(Scene scene,float3 p,device const Lamp& lamp,float2 uv,thread float3& wi){
    uint mode=uint(lamp.p.w);
    float2 delta=mode==1u?disk(uv.x,uv.y)*.5f:uv-.5f;
    float3 target=lamp.p.xyz+lamp.x.xyz*delta.x+lamp.y.xyz*delta.y;
    float3 d=target-p;
    float distance=length(d);
    wi=d/max(1.e-8f,distance);
    if(distance<.002f)return 0;
    float cosine=dot(lamp.z.xyz,wi);
    float k=1.f;
    if(mode<2u){
        if(cosine<=0.f)return 0;
        float t=sqrt(max(0.f,1.f-cosine*cosine));
        k=saturate(cosine-t*lamp.cone.z)*lamp.cone.w;
    }else if(mode==2u){
        k=smoothstep(lamp.cone.x,lamp.cone.y,cosine)*.25f;
    }else k=.25f;
    if(k<=0.f||!visible(scene,p,wi,distance))return 0;
    float scale=.25f*invPi*invPi*k/max(lamp.power.w,distance*distance);
    return lamp.power.rgb*scale;
}
inline float3 reflectedLighting(Scene scene,constant Rig& rig,device const Lamp* lights,
      device const Candidate* cells,float3 p,float3 n,thread uint& seed){
    uint base=cell(p,rig);
    float u=nextSample(seed);
    uint k=0;
    while(k+1<count&&cells[base+k].cumulative<u)k++;
    Candidate sample=cells[base+k];
    if(sample.pdf<1.e-8f)return 0;
    float3 wi;
    float2 q=float2(nextSample(seed),nextSample(seed));
    float3 power=direct(scene,p,lights[uint(sample.id)],q,wi);
    return power*(4.f*max(0.f,dot(wi,n))/sample.pdf);
}

inline void project(thread Record& out,float3 w,float3 L){
    float m=dot(L,luminance);
    out.mean.xyz+=L;
    out.x+=float4(L*(2*w.x),3.75f*m*w.x*w.y);
    out.y+=float4(L*(2*w.y),3.75f*m*w.y*w.z);
    out.z+=float4(L*(2*w.z),3.75f*m*w.z*w.x);
    out.l2.xy+=m*float2(.9375f*(w.x*w.x-w.y*w.y),.3125f*(3*w.z*w.z-1));
}

// Match the solid angle and luminance of the finite area lights in
// glossy reflections. Blender excludes these from a primary camera ray,
// while the rays stored in our local reflection atlas are secondary.
inline float3 luminousSurfaces(constant Rig& rig,device const Lamp* lights,
                                device const Candidate* cells,float3 p,float3 d,float distance){
    uint base=cell(p,rig);
    float3 sum=0.f;
    for(uint j=0;j<count;j++){
        device const Lamp& lamp=lights[uint(cells[base+j].id)];
        if(lamp.p.w>=2.f)continue;
        float c=dot(d,lamp.z.xyz);
        if(c<=.00001f)continue;
        float3 v=lamp.p.xyz-p;
        float t=dot(v,lamp.z.xyz)/c;
        if(t<=0.f||t>=distance)continue;
        float3 q=d*t-v;
        float w=lamp.x.w,h=lamp.y.w;
        float2 uv=float2(dot(q,lamp.x.xyz)/(w*w),dot(q,lamp.y.xyz)/(h*h));
        if(any(abs(uv)>.5f))continue;
        if(lamp.p.w>.5f&&dot(uv,uv)>.25f)continue;
        float area=w*h*(lamp.p.w>.5f?.25f*M_PI_F:1.f);
        float falloff=saturate(1.f-sqrt(saturate(1.f-c*c))*lamp.cone.z/c)*lamp.cone.w;
        sum+=lamp.power.rgb*(invPi*falloff/max(area,.0001f));
    }
    return sum;
}

kernel void integrate(Scene scene [[buffer(0)]],device const Vertex* v [[buffer(1)]],
                      device const uint* indices [[buffer(2)]],device const Finish* palette [[buffer(3)]],
                      constant Rig& rig [[buffer(4)]],device const Lamp* lights [[buffer(5)]],
                      device const Candidate* cells [[buffer(6)]],device const Site* sites [[buffer(7)]],
                      device Record* records [[buffer(8)]],constant Work& work [[buffer(9)]],
                      texture2d_array<float> atlas [[texture(0)]],texture2d<float> env [[texture(1)]],
                      constant Rig& morning [[buffer(10)]],constant Rig& twilight [[buffer(11)]],
                      texture2d<float> skyA [[texture(2)]],texture2d<float> skyB [[texture(3)]],
                      uint slot [[thread_position_in_grid]]){
    bool paired=work.kind==4u;
    bool surfel=work.kind==2u||paired;
    uint stride=surfel?32u:1u;
    uint lane=slot%stride;
    uint index=work.first+slot/stride;
    uint seed=index*19301587u+17297413u;
    float3 point=sites[index].p.xyz;
    Record output={},extras={};
    bool evening=rig.dome.z>.5f;
    float jitter=nextSample(seed),phi=nextSample(seed);
    Hit camera;camera.assume_geometry_type(geometry_type::triangle);
    if(work.kind==3u){
        // Visibility scout. Omit the unobservable backs of panels, the
        // inside of cushions and the sealed construction of the floor.
        float4 visibility=0.f;
        for(uint k=0;k<work.samples;k++){
            float3 d=orient(sites[index].n.xyz,disk((float(k)+jitter)/float(work.samples),fract(phi+float(k)*.61803398875f)));
            auto hit=camera.intersect(ray(point,d,epsilon,.75f),scene);
            float distance=hit.type==intersection_type::none?.75f:hit.distance;
            visibility+=float4(distance>.19f?1.f:0.f,distance>.065f?1.f:0.f,min(distance,.26f),distance>.46f?1.f:0.f);
        }
        output.mean=visibility/float(work.samples);
        records[index]=output;
        return;
    }
    seed+=lane*16923547u;
    for(uint k=lane;k<work.samples;k+=stride){
        // Scrambled spherical Fibonacci quadrature, with independent
        // cosine-weighted paths after the first intersection.
        float z=clamp(1.f-2.f*(float(k)+jitter)/float(work.samples),-1.f,1.f);
        float angle=2.f*M_PI_F*fract(phi+float(k)*.61803398875f);
        float3 D=float3(cos(angle)*sqrt(1.f-z*z),sin(angle)*sqrt(1.f-z*z),z);
        if(work.kind==1u)D=orient(sites[index].n.xyz,disk(nextSample(seed),nextSample(seed))*sites[index].n.w);
        if(surfel)D=orient(sites[index].n.xyz,disk((float(k)+jitter)/float(work.samples),fract(phi+float(k)*.61803398875f)));
        float3 d=D,p=point,result=0.f,gain=1.f;
        float3 changeA=0.f,changeB=0.f;
        uint bounce=0;
        bool first=true;
        for(uint leg=0;leg<=work.depth+8;leg++){
            auto hit=camera.intersect(ray(p,d,epsilon,120.f),scene);
            if(work.kind==1u && leg==0){
                float extent=hit.type==intersection_type::none?20.f:min(20.f,hit.distance);
                output.x.x+=extent;
                output.x.y+=extent*extent;
                if(rig.options.y>0.f){
                    float3 fixture=luminousSurfaces(rig,lights,cells,p,d,extent);
                    result+=fixture*rig.options.y;
                    output.y.xyz+=min(fixture,rig.options.x)*rig.options.y;
                }
            }
            if(hit.type==intersection_type::none){
                if(bounce==0)output.mean.w+=1.f;
                float3 horizon=gain*sky(d,env,rig);
                if(paired){
                    changeA+=gain*sky(d,skyA,morning)-horizon;
                    changeB+=gain*sky(d,skyB,twilight)-horizon;
                }
                if(surfel&&bounce==0)output.z.xyz+=horizon;
                result+=horizon;
                break;
            }
            uint off=hit.primitive_id*3u;
            uint ia=indices[off],ib=indices[off+1],ic=indices[off+2];
            Vertex a=v[ia];
            Finish f=palette[a.finish];
            float3 n=triangleNormal(v,ia,ib,ic);
            n*=dot(d,n)>0.f?-1.f:1.f;
            p+=d*hit.distance;
            if(first){
                output.l2.z+=saturate(hit.distance*3.f);
                output.l2.w+=f.optics.w;
                first=false;
            }
            if(f.optics.z>.001f){
                gain*=transmission(-dot(n,d),f.optics.z);
                p+=epsilon*d;continue;
            }
            float3 art=1.f;
            int page=int(evening?f.optics.y:f.optics.x);
            if(page==-2||page==-3){
                // The native sleep states use unlit glass and have no artwork.
                art=page==-2?float3(.0015f,.0029f,.0054f):float3(.004025f,.006512f,.014444f);
                f.pigment.w=page==-2?.194f:.21f;
                f.day.w=page==-2?0.f:.06f;
            }
            if(page>=0){
                float2 bc=hit.triangle_barycentric_coord;
                float2 uv=a.uv*(1.f-bc.x-bc.y)+v[ib].uv*bc.x+v[ic].uv*bc.y;
                art=atlas.sample(repeatfilter,uv,uint(page)).rgb;
            }
            float3 lit=evening?f.night.rgb:f.day.rgb;
            float3 emit=gain*lit*mix(float3(1.f),art,f.night.w);
            if(surfel&&bounce==0)output.z.xyz+=emit;
            result+=emit;
            if(bounce==work.depth)break;
            float metal=f.day.w;
            float3 albedo=f.pigment.rgb*art;
            float3 diffuse=albedo*((1.f-metal)*.958f);
            float3 f0=mix(float3(.04f),albedo,metal);
            float glint=powr(saturate(1.f+dot(d,n)),5.f);
            float3 spec=mix(f0,float3(1),glint);
            float prob=clamp(dot(spec,luminance)/max(.001f,dot(spec+diffuse,luminance)),.032f,.975f);
            p+=epsilon*n;
            if(max3(diffuse)>.001f){
                float3 irradiance=reflectedLighting(scene,rig,lights,cells,p,n,seed);
                float c=dot(n,rig.sun.xyz);
                float3 solar=0.f;
                if(c>0.f&&rig.solar.w>0.f)
                    solar=(c*invPi)*sunVisibility(scene,v,indices,palette,p,rig.sun.xyz);
                irradiance+=rig.solar.rgb*solar;
                if(paired){
                    changeA+=gain*diffuse*solar*(morning.solar.rgb-rig.solar.rgb);
                    float b=dot(n,twilight.sun.xyz);
                    float3 sunset=0.f;
                    if(b>0.f)sunset=twilight.solar.rgb*(b*invPi)*sunVisibility(scene,v,indices,palette,p,twilight.sun.xyz);
                    changeB+=gain*diffuse*(sunset-rig.solar.rgb*solar);
                }
                result+=gain*diffuse*irradiance;
            }
            if(nextSample(seed)<prob){
                float3 r=reflect(d,n);
                float a=f.pigment.w*f.pigment.w;
                d=orient(r,disk(nextSample(seed),nextSample(seed))*a);
                if(dot(n,d)<0.f)d=reflect(d,n);
                gain*=spec/prob;
            }else{
                d=orient(n,disk(nextSample(seed),nextSample(seed)));
                gain*=diffuse/(1.f-prob);
            }
            if(bounce>=2){
                float chance=clamp(max3(gain),.15f,.93f);
                if(nextSample(seed)>chance)break;
                gain/=chance;
            }
            bounce++;
        }
        // Limit rare fireflies only on indirect paths, preserving strip
        // highlights and the full energy of directly visible luminaires.
        float cap=rig.options.x;
        if(paired){
            // Day, cruise and dusk share all interior fixtures. Their
            // different suns and panoramas see the same path vertices.
            float3 a=max(result+changeA,0.f),b=max(result+changeB,0.f);
            float fa=min(1.f,cap/max(.000001f,dot(a,luminance)));
            float fb=min(1.f,cap/max(.000001f,dot(b,luminance)));
            float m=dot(a,luminance)*fa,t=dot(b,luminance)*fb;
            extras.mean+=float4(a*fa,m*m);
            extras.x+=float4(b*fb,t*t);
        }
        result*=min(1.f,cap/max(.000001f,dot(result,luminance)));
        if(surfel){float m=dot(result,luminance);output.x.w+=m*m;}
        if(work.kind==0u)project(output,D,result);
        else output.mean.xyz+=result;
    }
    if(surfel){
        output.mean=simd_sum(output.mean);
        output.x.w=simd_sum(output.x.w);
        output.z=simd_sum(output.z);
    }
    float inv=1.f/float(work.samples);
    output.mean*=inv;output.x*=inv;output.y*=inv;output.z*=inv;output.l2*=inv;
    if(work.kind!=1u){
        uint base=cell(point,rig);
        float3 local=0.f;
        for(uint j=0;j<count;j++){
            Candidate choice=cells[base+j];if(choice.pdf==0.f)continue;
            device const Lamp& lamp=lights[uint(choice.id)];
            uint rate=lamp.p.w>=2.f?max(1u,work.direct/4):work.direct;
            float invRate=1.f/float(rate);
            float2 random=float2(nextSample(seed),nextSample(seed));
            if(surfel)random=simd_broadcast_first(random);
            float3 sourceIrradiance=0.f;
            for(uint k=lane;k<rate;k+=stride){
                float2 uv=fract(random+float2((float(k)+.5f)*invRate,float(k)*.61803398875f));
                float3 wi;
                float3 L=direct(scene,point,lamp,uv,wi)*invRate;
                if(surfel)sourceIrradiance+=L*(4.f*max(0.f,dot(wi,sites[index].n.xyz)));
                else project(output,wi,L);
            }
            if(surfel){
                local+=sourceIrradiance;
                // Keep the two largest visible fixture contributions.
                // Their gloss is evaluated at the real eye at draw time.
                float power=simd_sum(dot(sourceIrradiance,luminance));
                if(power>output.y.y){
                    output.y.zw=output.y.xy;
                    output.y.xy=float2(choice.id+1.f,power);
                }else if(power>output.y.w)output.y.zw=float2(choice.id+1.f,power);
            }
        }
        if(surfel){
            // Integrate over the sun's finite solid angle. Only part of
            // the disc may be visible through a window, grille or curtain.
            float2 q=disk((float(lane)+jitter)/32.f,fract(phi+float(lane)*.61803398875f));
            float3 sunDir=orient(rig.sun.xyz,q*sin(.5f*rig.sun.w));
            float c=max(0.f,dot(sunDir,sites[index].n.xyz));
            if(paired){
                extras.mean=simd_sum(extras.mean)*inv;
                extras.x=simd_sum(extras.x)*inv;
                float ma=dot(extras.mean.xyz,luminance),mb=dot(extras.x.xyz,luminance);
                extras.mean.w=sqrt(max(0.f,extras.mean.w-ma*ma)*inv);
                extras.x.w=sqrt(max(0.f,extras.x.w-mb*mb)*inv);
                float3 dA=orient(morning.sun.xyz,q*sin(.5f*morning.sun.w));
                float3 dB=orient(twilight.sun.xyz,q*sin(.5f*twilight.sun.w));
                float ca=dot(dA,sites[index].n.xyz),cb=dot(dB,sites[index].n.xyz);
                float3 a=local,b=local;
                if(ca>0.f)a+=sunVisibility(scene,v,indices,palette,point,dA)*morning.solar.xyz*(ca*invPi/32.f);
                if(cb>0.f)b+=sunVisibility(scene,v,indices,palette,point,dB)*twilight.solar.xyz*(cb*invPi/32.f);
                extras.y.xyz=simd_sum(a);
                extras.z.xyz=simd_sum(b);
                extras.mean.xyz+=extras.y.xyz;
                extras.x.xyz+=extras.z.xyz;
            }
            if(c>0.f)local+=sunVisibility(scene,v,indices,palette,point,sunDir)*rig.solar.xyz*(c*invPi/32.f);
            output.x.xyz=simd_sum(local);
            float lum=dot(output.mean.xyz,luminance);
            output.x.w=sqrt(max(0.f,output.x.w-lum*lum)*inv);
            output.mean.xyz+=output.x.xyz;
            if(lane!=0)return;
        }else{
            float3 sun=sunVisibility(scene,v,indices,palette,point,rig.sun.xyz)*rig.solar.xyz*(.25f*invPi);
            project(output,rig.sun.xyz,sun);
        }
    }
    records[index]=output;
    if(paired)records[index+work.total]=extras;
}
