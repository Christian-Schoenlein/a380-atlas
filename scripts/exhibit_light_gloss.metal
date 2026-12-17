
// Incoming radiance from actual surfaces around the engine axis. Each
// direction is filtered by the nominal material GGX reflection lobe.
struct GlossSeed { float4 start,direction; };
inline float3 sampleGloss(float3 d,float r,uint i,uint count,float phase,thread uint& seed){
    float3 x=normalize(cross(d,abs(d.z)<.88f?float3(0,0,1):float3(1,0,0)));
    float a=r*r;
    float u=(i+rand01(seed))/(count*(1.f+a*a));
    float c=1.f-2.f*u*a*a/(1.f-u+u*a*a);
    float phi=2*M_PI_F*fract(phase+i*.61803398875f);
    return c*d+sqrt(saturate(1.f-c*c))*(cos(phi)*x+sin(phi)*cross(d,x));
}
kernel void gloss(Scene scene [[buffer(0)]],device const Vertex* v [[buffer(1)]],device const uint* ix [[buffer(2)]],
                 device const GlossSeed* points [[buffer(3)]],device float4* out [[buffer(4)]],
                 constant Rig& rig [[buffer(5)]],device const Lamp* lights [[buffer(6)]],
                 device const Paint* paint [[buffer(7)]],constant Work& work [[buffer(8)]],
                 texture2d<float> env [[texture(0)]],uint id [[thread_position_in_grid]]){
    id+=work.start;

    uint width=work.area;
    uint sample=id/(width*width);
    GlossSeed g=points[sample];
    intersector<triangle_data> gather;
    gather.assume_geometry_type(geometry_type::triangle);
    float3 point=g.start.xyz;
    auto first=gather.intersect(ray(point,g.direction.xyz,eps,g.start.w),scene);
    if(first.type==intersection_type::none){out[id]=float4(0.f);return;}
    uint k=first.primitive_id*3;
    float3 a=v[ix[k]].p,b=v[ix[k+1]].p,c=v[ix[k+2]].p;
    float3 normal=normalize(cross(b-a,c-a));
    if(dot(normal,g.direction.xyz)>0.f)normal=-normal;
    point+=g.direction.xyz*first.distance+1.6f*eps*normal;
    // Tangent reference follows the radial profile, preventing a screen-
    // locked reflection as the rotor passes through the light rig.
    float3 er=normalize(float3(0.f,point.yz));
    // Approximate the mean foil lean once per family. Capture and
    // reconstruction use this same canonical frame at every chord site.
    float hand=(point.x>3.32f&&point.x<4.77f)?-1.f:1.f;
    float3 tangent=float3(0.f,-er.z,er.y);
    float slope=point.x<3.32f?1.12f:(point.x<4.f?1.35f:.47f);
    float3 axis=normalize(tangent-float3(hand*slope,0.f,0.f))*sign(dot(normal,tangent));
    float3 tx=normalize(cross(er,axis));
    float3 ty=cross(axis,tx);
    float2 uv=(float2(id%width,(id/width)%width)+.5f)*(2.f/width)-1.f;
    float2 xy=float2(uv.x+uv.y,uv.y-uv.x)*.5f;
    float3 dir=normalize(tx*xy.x+ty*xy.y+axis*(1.f-abs(xy.x)-abs(xy.y)));
    uint main=uint(rig.options.x),total=main;
    uint local[4]={};float scores[4]={};
    uint seed=id*7867u+106765u;
    float phase=rand01(seed);
    float3 sum=0.f;
    float weight=0.f;
    // Account for the finite footprint of the 16x16 directional texels.
    for(uint i=0;i<work.samples;i++){
        float3 D=sampleGloss(dir,.8f*g.direction.w,i,work.samples,phase,seed);
        if(dot(D,normal)<0)D=reflect(D,normal);
        float escape=0.f;
        float3 L=radiance(scene,v,ix,rig,lights,paint,work,env,local,scores,main,total,point,D,true,seed,escape);
        float w=saturate(dot(D,dir));
        L*=min(1.f,(escape>0?24.f:8.f)/max(.001f,dot(L,luma)));
        sum+=L*w;
        weight+=w;
    }
    out[id]=float4(sum/max(weight,.001f),1.f);
}
