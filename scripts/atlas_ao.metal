#include <metal_stdlib>
#include <metal_raytracing>
using namespace metal;
using namespace raytracing;

struct Vertex { packed_float3 p; char4 n; };
struct Work { float4x4 toWorld,toObject; uint instance,count,offset; float bias; uint n; };

inline float attenuation(float distance,float radius) {
    float a=saturate(1.f-distance/radius);
    return a*a;
}

// A cosine-weighted Fibonacci disk with a per-position azimuthal rotation.
// Cast once in the assembly, retracing in the mesh only when a nearby
// neighbour got in the way. Distances are world metres even under scaling.
kernel void integrate(instance_acceleration_structure scene [[buffer(0)]],
                      primitive_acceleration_structure part [[buffer(1)]],
                      device const Vertex *verts [[buffer(2)]],
                      device float2 *vis [[buffer(3)]],
                      constant Work &work [[buffer(4)]],
                      device const uint *indices [[buffer(5)]],
                      device const uint *probes [[buffer(6)]],
                      uint id [[thread_position_in_grid]]) {
    id+=work.offset;
    Vertex v;
    if(id<work.n)v=verts[id];
    else{
        uint j=probes[id-work.n];
        Vertex a=verts[indices[j]],b=verts[indices[j+1]],c=verts[indices[j+2]];
        v.p=(float3(a.p)+float3(b.p)+float3(c.p))/3.f;
        v.n=char4((short4(a.n)+short4(b.n)+short4(c.n))/3);
    }
    if(v.n.w>0){vis[id]=1.f;return;}
    float3 p=(work.toWorld*float4(float3(v.p),1.f)).xyz;
    float3 n=normalize((float4(float3(v.n.xyz),0.f)*work.toObject).xyz);
    float3 x=normalize(cross(n,abs(n.z)<.92f?float3(0,0,1):float3(0,1,0)));
    float3 y=cross(n,x);
    uint3 xyz=as_type<uint3>(int3(round(float3(v.p)*8192.f)));
    uint h=(xyz.x*0x85ebca6bu)^(xyz.y*0xc2b2ae35u)^(xyz.z*0x9e3779b9u);
    h^=h>>16; h*=0x7feb352du; h^=h>>15;
    float start=float(h)*1.46291808e-9f;
    float3 origin=p+n*(v.n.w<0?-float(v.n.w)*.001f:work.bias);
    float3 localOrigin=(work.toObject*float4(origin,1.f)).xyz;
    intersector<triangle_data,instancing> whole;
    intersector<triangle_data> own;
    whole.assume_geometry_type(geometry_type::triangle);
    own.assume_geometry_type(geometry_type::triangle);
    constexpr float shortRange=.30f,longRange=1.55f;
    float2 sum=0.f;
    for(uint k=0;k<work.count;k++){
        float r2=(float(k)+.5f)/float(work.count);
        float a=start+k*2.39996323f;
        float3 d=n*sqrt(1.f-r2)+(cos(a)*x+sin(a)*y)*sqrt(r2);
        auto hit=whole.intersect(ray(origin,d,.00018f,longRange),scene,0xff);
        if(hit.type==intersection_type::none)continue;
        float t=hit.distance;
        float near=attenuation(t,shortRange);
        sum.y+=mix(near,attenuation(t,longRange),.74f);
        if(t>=shortRange)continue;
        if(hit.instance_id==work.instance)sum.x+=near;
        else{
            float3 dir=(work.toObject*float4(d,0.f)).xyz;
            auto self=own.intersect(ray(localOrigin,dir,.00018f,shortRange),part);
            if(self.type!=intersection_type::none)sum.x+=attenuation(self.distance,shortRange);
        }
    }
    vis[id]=saturate(1.f-sum/float(work.count));
}
