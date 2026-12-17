// The common pass lights the first surface directly. Secondary paths
// must see the light through the glossy lobe too. Evaluate the area lights
// explicitly here. They are analytic surfaces, not in the triangle BVH,
// so continuation cannot count that light again.
struct Surface {
    vec3 n,view,base,f0,normalization;
    float alpha,nv,rootV;
};
vec3 fresnel(vec3 f0,float d){
    float t=1.-sat(d);
    return f0+(1.-f0)*t*t*t*t*t;
}
float root(float a,float c){return sqrt(c*c*(1.-a*a)+a*a);}
Surface surface(vec3 n,vec3 wo,vec3 pigment,Finish f,uint id){
    float a=max(.0025,f.pigment.w*f.pigment.w),nv=max(.00001,dot(n,wo));
    float metal=f.day.w;
#ifdef CALIBRATED
    // Integrate the unresolved weave over the second and later bounces.
    vec4 dye=finishTable[id].dye;
    vec3 chip=clamp(pigment*dye.rgb,0.,1.);
    float x=clamp(80.*nv-.5,0.,78.99999);
    int q=int(x)*2;
    vec4 lo=mix(finishTable[id].response[q],finishTable[id].response[q+2],fract(x));
    vec4 hi=mix(finishTable[id].response[q+1],finishTable[id].response[q+3],fract(x));
    vec3 base=mix(vec3(lo.x),vec3(lo.y),chip);
    vec3 gloss=mix(vec3(lo.z),vec3(hi.x),chip)+chip*(1.-chip)*(4.*lo.w-2.*(lo.z+hi.x));
    vec3 f0=mix(vec3(dye.w),chip,metal);
    vec3 norm=clamp(gloss/max(vec3(.001),mix(vec3(hi.y),vec3(hi.z),f0)),.125,8.);
#else
    vec3 base=pigment*((1.-metal)*.958);
    vec3 f0=mix(vec3(.04),pigment,metal);
    vec3 norm=vec3(1.);
#endif
    return Surface(n,wo,base,f0,norm,a,nv,root(a,nv));
}
// pi times the cosine-weighted, height-correlated Smith / GGX BSDF.
// directLight and the analytic suns already contain the Lambertian 1/pi.
vec3 scatter(Surface s,vec3 wi){
    float nl=dot(s.n,wi);
    if(nl<=0.)return vec3(0.);
    vec3 h=normalize(s.view+wi);
    float nh=sat(dot(s.n,h));
    float den=1.-nh*nh*(1.-s.alpha*s.alpha);
    float a=s.alpha/max(1.e-7,den);
    float smith=.5/max(1.e-8,s.nv*root(s.alpha,nl)+nl*s.rootV);
    return (s.base+s.normalization*fresnel(s.f0,dot(s.view,h))*(a*a*smith))*nl;
}
vec3 secondary(vec3 p,Surface s,inout uint seed){
    uint base=cell(p);
    float u=nextSample(seed);
    uint k=0;
    while(k+1<count&&cells[base+k].cumulative<u)k++;
    Candidate light=cells[base+k];
    if(light.pdf<1.e-8)return vec3(0.);
    vec3 wi;
    vec2 q;q.x=nextSample(seed);q.y=nextSample(seed);
    vec3 energy=directLight(p,lights[uint(light.id)],q,wi);
    if(max3(energy)<=0.)return vec3(0.);
    return energy*(4./light.pdf)*scatter(s,wi);
}
vec3 sunlightAt(vec3 p,Surface s,Rig skyRig){
    if(skyRig.solar.w<=0.||dot(s.n,skyRig.sun.xyz)<=0.)return vec3(0.);
    return (skyRig.solar.rgb*invPi)*sunVisibility(p,skyRig.sun.xyz)*scatter(s,skyRig.sun.xyz);
}
// A uniform spherical cap in stretched view space samples visible normals.
// Reflect about that half vector. The NDF, the Jacobian and the visibility
// of the outgoing leg cancel, leaving only F times the Smith G2/G1 ratio.
bool continuePath(Surface s,inout vec3 weight,inout vec3 d,inout uint seed){
    vec3 glossy=s.normalization*fresnel(s.f0,s.nv);
    float p=clamp(dot(glossy,luminance)/max(.001,dot(glossy+s.base,luminance)),.035,.975);
    if(nextSample(seed)>=p){
        d=orient(s.n,sampleDisk(seed));
        weight*=s.base/(1.-p);
        return max3(weight)>0.;
    }
    vec3 x=normalize(cross(s.n,abs(s.n.z)<.87?vec3(0,0,1):vec3(0,1,0)));
    vec3 y=cross(s.n,x);
    vec3 eye=normalize(vec3(s.alpha*dot(s.view,x),s.alpha*dot(s.view,y),s.nv));
    float phi=2.*pi*nextSample(seed);
    float z=1.-min(.99999988,nextSample(seed))*(1.+eye.z);
    vec3 h=eye+vec3(vec2(cos(phi),sin(phi))*sqrt(sat(1.-z*z)),z);
    h=normalize(s.alpha*(x*h.x+y*h.y)+s.n*h.z);
    d=reflect(-s.view,h);
    float nl=dot(s.n,d);
    if(nl<=0.)return false;
    float g=nl*(s.nv+s.rootV)/(s.nv*root(s.alpha,nl)+nl*s.rootV);
    weight*=s.normalization*fresnel(s.f0,dot(s.view,h))*(g/p);
    return true;
}
