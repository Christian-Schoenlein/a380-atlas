
inline float3 unfolded(float2 uv){
    float3 d=float3(uv,1.f-abs(uv.x)-abs(uv.y));
    if(d.z<0.f)d.xy=(1.f-abs(uv.yx))*select(float2(1.f),float2(-1.f),uv<0.f);
    return normalize(d);
}
// Integral of the secondary radiance and fractional blockage in equal
// strata of the reflection lobe. Unblocked primary sky directions stay
// analytic in the viewer, so that very smooth surfaces keep the HDR detail.
kernel void sphereReturn(primitive_acceleration_structure scene [[buffer(0)]],
                 device const Vertex* vertices [[buffer(1)]],
                 device const uint* indices [[buffer(2)]],
                 device const Contact* points [[buffer(3)]],
                 device half4* output [[buffer(4)]],
                 constant Rig& rig [[buffer(5)]],
                 device const Sample* samples [[buffer(6)]],
                 constant Work& work [[buffer(7)]],
                 texture2d<float> sky [[texture(0)]],
                 texture2d<float> apron [[texture(1)]],
                 texture2d<float> stand [[texture(2)]],
                 uint id [[thread_position_in_grid]]){
    id+=work.start;
    const uint side=work.areaSamples;
    uint probe=id/(side*side);
    Contact rec=points[probe];
    float3 front=normalize(float3(rec.n));
    float3 first=float3(rec.p)+front*.006f;
    float2 uv=float2(id%side,id/side%side);
    float4 sum=0.f;
    intersector<triangle_data> hit;hit.assume_geometry_type(geometry_type::triangle);
    uint state=id*92319u+15531u;
    float jitter=rand01(state);
    for(uint rayId=0;rayId<work.samples;rayId++){
        float2 sub=float2((rayId+.5f)/float(work.samples),fract((rayId+.5f)*.61803398875f+jitter));
        float3 d=unfolded((uv+sub)*(2.f/float(side))-1.f);
        // Mirror the back half across the tangent plane. This extends
        // smooth, convex sheets through the interpolation footprint at grazing.
        d-=min(0.f,dot(d,front))*2.f*front;
        float3 p=first,gain=1.f,radiance=0.f;
        float returns=0.f;
        for(uint leg=0;leg<=work.bounces;leg++){
            float ground=rig.env.z>0.f&&d.z<0.f?max(.00051f,-p.z/d.z):1.e5f;
            auto h=hit.intersect(ray(p,d,.0005f,ground),scene);
            if(h.type==intersection_type::none){
                if(ground<1.e5f){
                    float2 xy=(p.xy+d.xy*ground-float2(36,0))/160.f+.5f;
                    radiance+=gain*pavementReturn(apron,stand,rig,xy,d);
                    returns=1.f;
                }else if(leg>0)radiance+=gain*worldLight(d,sky,rig);
                break;
            }
            returns=1.f;
            if(leg==work.bounces)break;
            uint base=h.primitive_id*3;
            Vertex a=vertices[indices[base]],b=vertices[indices[base+1]],c=vertices[indices[base+2]];
            float3 n=cross(float3(b.p)-float3(a.p),float3(c.p)-float3(a.p));
            if(length_squared(n)<1.e-24f)break;
            n=normalize(n);if(dot(d,n)>0.f)n=-n;
            p+=d*h.distance+n*.0015f;
            #ifdef PANEL_GGX
            if(!scatter(scene,rig,p,n,a.base,state,d,gain,radiance))break;
            #else
            gain*=float3(a.base.rgb)*(1.f/255.f);
            if(max(gain.r,max(gain.g,gain.b))<.002f)break;
            float facing=dot(n,rig.sun.xyz);
            if(facing>0&&clear(scene,p,rig.sun.xyz,150.f))radiance+=gain*rig.solar.rgb*(invPi*facing);
            if(rig.env.z>0.f)for(uint k=0;k<2;k++){
                float2 halfUV=float2(rand01(state),rand01(state))-.5f;
                float3 wi;
                float3 el=lamp(scene,p,rig.areas[k],halfUV,wi);
                radiance+=gain*el*(4.f*max(0.f,dot(n,wi)));
            }
            d=hemisphere(n,state);
            #endif
        }
        sum+=float4(radiance,returns);
    }
    output[id]=half4(sum/float(work.samples));
}
