
// A reflected ray approaching a sheet from one side should see light on
// that side. The two sides of the wings and the fin are recorded separately.
struct Contact{packed_float3 p;uchar4 albedo;packed_float3 n;uint address;};

// The return from concrete is directional even at its 0.67 roughness.
// Reuse the two independently sampled apron fields. Reconstruct the diffuse
// pigment, evaluate GGX for the sun and integrate the broad environment lobe.
inline float3 pavementReturn(texture2d<float> apron,texture2d<float> stand,constant Rig& rig,float2 uv,float3 ray){
    float3 lambert=apron.sample(groundfilter,uv).rgb;
    float4 area=stand.sample(groundfilter,uv);
    float3 lit=rig.solar.rgb*(rig.sun.z*area.w);
    float3 paint=clamp(lambert/max(float3(.001f),.94f*(area.rgb+lit*invPi)),.02f,.75f);
    float3 V=-ray,L=rig.sun.xyz;
    float3 H=normalize(V+L);
    float NV=max(.00001f,V.z),NL=max(.00001f,L.z);
    const float r=.67f,a2=r*r*r*r;
    float nd=(a2-1.f)*H.z*H.z+1.f;
    float D=a2*invPi/(nd*nd);
    float G=.5f/(NL*sqrt(a2+(1.f-a2)*NV*NV)+NV*sqrt(a2+(1.f-a2)*NL*NL));
    float3 f0=.923f*.04f+.077f*paint;
    float3 fresnel=mix(f0,float3(1.f),powr(saturate(1.f-dot(V,H)),5.f));
    float4 t=r*float4(-1.f,-.0275f,-.572f,.022f)+float4(1.f,.0425f,1.04f,-.04f);
    float v=min(t.x*t.x,exp2(-9.28f*NV))*t.x+t.y;
    float2 split=float2(-1.04f,1.04f)*v+t.zw;
    float3 indirect=area.rgb*(f0*split.x+split.y);
    return max(.0f,lambert*.896f+lit*(D*G)*fresnel+indirect);
}

// Isotropic GGX, Smith masking, dielectric or tinted conductor. Material
// energy and direction are both carried through further reflected paths.
struct Coating {float3 diffuse,f0;float alpha,prob;};
inline Coating coating(uchar4 key){
    float3 pigment=float3(key.rgb)*(1.f/255.f);
    float m=float(key.w&15)*(1.f/15.f);
    float r=max(.115f,float(key.w>>4)*(1.f/15.f));
    float3 diffuse=pigment*(.953f*(1.f-m));
    float3 spec=mix(float3(.04f),pigment,m);
    float chance=dot(spec,luma)/max(.001f,dot(spec+diffuse,luma));
    return Coating{diffuse,spec,r*r,clamp(chance,.075f,.985f)};
}
inline float3 coatedRay(Coating mat,float3 n,float3 V,float3 L,thread float& density){
    float NV=max(.00001f,dot(n,V)),NL=max(.0f,dot(n,L));
    float3 h=normalize(L+V);
    float NH=saturate(dot(n,h)),VH=saturate(dot(V,h));
    float a=mat.alpha*mat.alpha,den=(a-1.f)*NH*NH+1.f;
    float D=a*invPi/(den*den);
    float gV=sqrt(a+(1.f-a)*NV*NV),gL=sqrt(a+(1.f-a)*NL*NL);
    float visibility=.5f/max(.000001f,NL*gV+NV*gL);
    float3 spec=mix(mat.f0,float3(1.f),powr(1.f-VH,5.f))*D*visibility;
    // Visible-normal density after the half-vector to light Jacobian.
    density=mix(NL*invPi,.5f*D/(NV+gV),mat.prob);
    return NL*(mat.diffuse*invPi+spec);
}
inline float3 specDirection(float3 n,float3 wo,float alpha,thread uint& state){
    // Stretch to an isotropic unit hemisphere, sample its visible disk,
    // undo the stretch and transform back into world coordinates.
    float3 x=normalize(cross(n,abs(n.z)<.88f?float3(0,0,1):float3(1,0,0)));
    float3 y=cross(n,x);
    float3 v=normalize(float3(alpha*dot(x,wo),alpha*dot(y,wo),max(.0001f,dot(n,wo))));
    float3 u=v.z<.99999f?normalize(float3(-v.y,v.x,0.f)):float3(1,0,0);
    float3 w=cross(v,u);
    float r=sqrt(rand01(state)),phi=2.f*M_PI_F*rand01(state);
    float a=r*cos(phi),b=r*sin(phi);
    b=mix(sqrt(max(0.f,1.f-a*a)),b,.5f+.5f*v.z);
    float3 lens=a*u+b*w+sqrt(max(0.f,1.f-a*a-b*b))*v;
    float3 h=normalize(x*(lens.x*alpha)+y*(lens.y*alpha)+n*max(0.f,lens.z));
    return reflect(-wo,h);
}

inline bool scatter(primitive_acceleration_structure scene,constant Rig& rig,
                    float3 p,float3 n,uchar4 key,thread uint& state,
                    thread float3& d,thread float3& gain,thread float3& L){
    float3 wo=-d;
    Coating mat=coating(key);
    float pdf=0.f;
    if(dot(n,rig.sun.xyz)>0.f&&clear(scene,p,rig.sun.xyz,150.f)){
        L+=min(8.f,gain*rig.solar.rgb*coatedRay(mat,n,wo,rig.sun.xyz,pdf));
    }
    if(rig.env.z>0.f)for(uint k=0;k<2;k++){
        float2 uv=float2(rand01(state),rand01(state))-.5f;
        float3 wi;
        float3 el=lamp(scene,p,rig.areas[k],uv,wi);
        L+=min(8.f,gain*el*(4.f*M_PI_F)*coatedRay(mat,n,wo,wi,pdf));
    }
    d=rand01(state)<mat.prob?specDirection(n,wo,mat.alpha,state):hemisphere(n,state);
    if(dot(d,n)<=0.f)return false;
    float3 f=coatedRay(mat,n,wo,d,pdf);
    gain*=f/max(.00001f,pdf);
    return max(gain.r,max(gain.g,gain.b))>.001f;
}

kernel void surfaceRadiance(primitive_acceleration_structure scene [[buffer(0)]],
                 device const Vertex* vertices [[buffer(1)]],
                 device const uint* indices [[buffer(2)]],
                 device const Contact* points [[buffer(3)]],
                 device float4* output [[buffer(4)]],
                 constant Rig& rig [[buffer(5)]],
                 device const Sample* samples [[buffer(6)]],
                 constant Work& work [[buffer(7)]],
                 texture2d<float> sky [[texture(0)]],
                 texture2d<float> apron [[texture(1)]],
                 texture2d<float> stand [[texture(2)]],
                 uint id [[thread_position_in_grid]]){
    id+=work.start;
    Contact rec=points[id];
    float3 normal=float3(rec.n),point=float3(rec.p)+normal*.0014f;
    #ifndef ATLAS_PRIMARY
    float3 pigment=clamp(float3(rec.albedo.rgb)/255.f,.008f,.995f);
    #endif
    float3 result=0.f;
    #ifndef ATLAS_PRIMARY
    float solar=max(0.f,dot(normal,rig.sun.xyz));
    if(solar>0.f&&clear(scene,point,rig.sun.xyz,150.f))
        result+=solar*rig.solar.rgb*invPi;
    #else
    float variance=0.f;
    #endif
    intersector<triangle_data> hit;hit.assume_geometry_type(geometry_type::triangle);
    float3 indirect=0.f;
    uint state=id*92319u+15531u;
    for(uint i=0;i<work.samples;i++){
        float3 d=samples[i].direction.xyz;
        float3 p=point,gain=float3(4.f*dot(d,normal));
        if(gain.x<=0.f)continue;
        float3 L=0.f;
        for(uint leg=0;leg<=work.bounces;leg++){
            float ground=rig.env.z>0.f&&d.z<0.f?max(.00051f,-p.z/d.z):1.e5f;
            auto h=hit.intersect(ray(p,d,.0005f,ground),scene);
            if(h.type==intersection_type::none){
                if(ground<1.e5f){
                    float2 uv=(p.xy+d.xy*ground-float2(36,0))/160.f+.5f;
                    L+=gain*pavementReturn(apron,stand,rig,uv,d);
                }else L+=gain*(leg==0?samples[i].radiance.rgb:worldLight(d,sky,rig));
                break;
            }
            if(leg==work.bounces)break;
            uint base=h.primitive_id*3;
            Vertex a=vertices[indices[base]],b=vertices[indices[base+1]],c=vertices[indices[base+2]];
            float3 n=cross(float3(b.p)-float3(a.p),float3(c.p)-float3(a.p));
            if(length_squared(n)<1.e-24f)break;
            n=normalize(n);if(dot(d,n)>0.f)n=-n;
            p+=d*h.distance+n*.0015f;
            #ifdef PANEL_GGX
            if(!scatter(scene,rig,p,n,a.base,state,d,gain,L))break;
            #else
            gain*=float3(a.base.rgb)*(1.f/255.f);
            if(max(gain.r,max(gain.g,gain.b))<.002f)break;
            float facing=dot(n,rig.sun.xyz);
            if(facing>0&&clear(scene,p,rig.sun.xyz,150.f))L+=gain*rig.solar.rgb*(invPi*facing);
            if(rig.env.z>0.f)for(uint k=0;k<2;k++){
                float2 uv=float2(rand01(state),rand01(state))-.5f;
                float3 wi;
                float3 el=lamp(scene,p,rig.areas[k],uv,wi);
                L+=gain*el*(4.f*max(0.f,dot(n,wi)));
            }
            d=hemisphere(n,state);
            #endif
        }
        indirect+=L;
        #ifdef ATLAS_PRIMARY
        float Y=dot(L,luma);
        variance+=Y*Y;
        #endif
    }
    result+=indirect/float(work.samples);
    if(rig.env.z>0.f){
        for(uint k=0;k<2;k++)for(uint j=0;j<work.areaSamples;j++){
            float2 uv=float2((j+.5f)/float(work.areaSamples),fract((j+.5f)*.61803398875f))-.5f;
            float3 wi;
            float3 el=lamp(scene,point,rig.areas[k],uv,wi);
            result+=el*(4.f*max(0.f,dot(normal,wi))/float(work.areaSamples));
        }
    }
    #ifdef ATLAS_PRIMARY
    float avg=dot(indirect,luma)/float(work.samples);
    float error=sqrt(max(0.f,variance/float(work.samples)-avg*avg)/float(work.samples));
    output[id]=float4(result,error);
    #else
    output[id]=float4(result*pigment,1.f);
    #endif
}
