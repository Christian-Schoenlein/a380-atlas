// Additional visibility of the work lights. The parent exhibit kernel
// already integrates their diffuse energy and multiple indirect bounces.
// Here the sampler uses the finite rectangle seen by a glossy receiver.
kernel void workVisibility(Scene scene [[buffer(0)]],device const float4* points [[buffer(3)]],
                     device float4* out [[buffer(4)]],device const Lamp* lights [[buffer(6)]],
                     constant Work& work [[buffer(8)]],uint id [[thread_position_in_grid]]){
    id+=work.start;
    float3 p=points[id].xyz;
    uint area=uint(points[id].w);
    if(area<3){out[id]=float4(0.f);return;}
    uint start=area==3?2:5+(area-4)*4;
    float4 weights=0.f;
    for(uint i=0;i<(area==3?3u:4u);i++){
        device const Lamp& source=lights[start+i];
        float visible=0.f,total=0.f;
        for(uint k=0;k<work.samples;k++){
            float u=(k+.5f)/work.samples;
            float2 uv=float2(u,fract((k+.5f)*.61803398875f));
            float3 d;float distance;
            float power=lamp(p,source,uv,d,distance).x;
            if(power<=0.f)continue;
            total+=power;
            if(clear(scene,p,d,distance))visible+=power;
        }
        weights[i]=total>.000001f?visible/total:0.f;
    }
    out[id]=weights;
}
