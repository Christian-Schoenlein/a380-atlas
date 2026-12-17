// The azimuth and X component occupy twelve bits each. An exact integer
// float carries both without changing the existing 32-byte site format.
vec3 foilNormal(float code){
    float a=mod(code,4096.)*(2.*pi/4096.);
    float x=floor(code/4096.)*(2./4095.)-1.;
    return vec3(x,sqrt(max(0.,1.-x*x))*vec2(cos(a),sin(a)));
}
vec3 foilView(vec3 n,vec3 ray){
    vec3 wi=normalize(ray+n*max(0.,.04-dot(n,ray)));
    return reflect(-wi,n);
}
// Project cosine-sampled incident radiance onto the unit disk. These five
// real Zernike functions are orthogonal with unit RMS, so the low-order
// lobe can be widened at runtime with the actual microfacet roughness.
void surfaceMoment(inout Record m,vec3 n,vec3 ray,float y){
    vec3 t=normalize(cross(n,abs(n.z)<.87?vec3(0,0,1):vec3(0,1,0)));
    vec2 p=vec2(dot(t,ray),dot(cross(n,t),ray));
    m.x+=vec4(2.*p,sqrt(12.)*(dot(p,p)-.5),sqrt(6.)*(p.x*p.x-p.y*p.y))*y;
    m.y.x+=2.*sqrt(6.)*p.x*p.y*y;
}

void studyLight(inout Record value,Record moments,vec3 point,vec3 n,uint lane,
                float jitter,float phi,inout uint seed){
    vec3 reflected=value.mean.xyz;
    float inv=1./max(1.e-6,float(work.samples)*dot(reflected,luminance));
    vec4 moment=subgroupAdd(moments.x)*inv;
    float last=subgroupAdd(moments.y.x)*inv;
    float shadow[6]=float[6](0.,0.,0.,0.,0.,0.);
    vec3 flux=vec3(0.);
    // The visibility of each finite source is separate from the total
    // energy. Analytic highlights therefore continue moving with the eye.
    for(uint i=0u;i<6u;i++){
        if(i>=uint(rig.extra.x))break;
        vec2 shift;
        shift.x=nextSample(seed);
        shift.y=nextSample(seed);
        shift=subgroupBroadcastFirst(shift);
        float scale=1./float(work.direct);
        vec4 openArea=vec4(0.),fullArea=vec4(0.);
        Lamp lamp=lights[i];
        // Resolve four regions in source space. Subdivide long striplights
        // along their major axis. Square softboxes use four quadrants.
        vec2 split=lamp.x.w>2.2*lamp.y.w?vec2(4,1):(lamp.y.w>2.2*lamp.x.w?vec2(1,4):vec2(2));
        for(uint k=lane;k<work.direct;k+=32){
            vec2 uv=fract(shift+vec2((float(k)+.5)*scale,float(k)*.61803398875));
            vec3 wi;
            float d;
            vec3 L=unshadowed(point,lamp,uv,wi,d)*(4.*scale);
            float cosine=max(0.,dot(wi,n));
            float weight=dot(L,luminance)*(.18+.82*cosine);
            ivec2 tile=ivec2(split*uv);
            int kTile=tile.x+int(split.x)*tile.y;
            fullArea[kTile]+=weight;
            if(weight>0.&&visible(point,wi,d)){
                openArea[kTile]+=weight;
                flux+=L*cosine;
            }
        }
        vec4 coverage=subgroupAdd(openArea)/max(vec4(1.e-10),subgroupAdd(fullArea));
        shadow[i]=dot(round(15.*coverage),vec4(1.,16.,256.,4096.));
    }
    // Resolve the practical lamps which remain in the cutaway. These
    // are much smaller than the main light boxes, and span both decks.
    if(rig.extra.y>.5){
        uint base=cell(point);
        uint perLamp=max(32u,32u*((work.direct+127u)/128u));
        for(uint i=0u;i<count;i++){
            Candidate candidate=cells[base+i];
            if(candidate.pdf==0.)break;
            if(candidate.id<rig.extra.x)continue;
            Lamp lamp=lights[uint(candidate.id)];
            vec2 shift;
            shift.x=nextSample(seed);
            shift.y=nextSample(seed);
            shift=subgroupBroadcastFirst(shift);
            float scale=1./float(perLamp);
            for(uint j=lane;j<perLamp;j+=32u){
                vec2 uv=fract(shift+vec2((float(j)+.5)*scale,float(j)*.61803398875));
                vec3 wi;
                vec3 L=directLight(point,lamp,uv,wi);
                flux+=L*(4.*scale*max(0.,dot(wi,n)));
            }
        }
    }
    float sun=0.;
    if(rig.solar.w>0.){
        vec2 q=disk((float(lane)+jitter)/32.,fract(phi+float(lane)*.61803398875));
        vec3 wi=orient(rig.sun.xyz,q*sin(.5*rig.sun.w));
        vec3 trans=sunVisibility(point,wi);
        sun=subgroupAdd(dot(trans,luminance))*(1./32.);
        flux+=trans*rig.solar.rgb*(max(0.,dot(n,wi))*invPi/32.);
    }
    value.mean.xyz+=subgroupAdd(flux);
    value.x=vec4(reflected,last);
    value.y=moment;
    value.z=vec4(shadow[0],shadow[1],shadow[2],shadow[3]);
    value.l2=vec4(shadow[4],shadow[5],sun,value.mean.w);
}

// For polished housings, the sky can be occluded at the reflection
// angle while still filling much of the hemisphere. Resolve this separately
// from light reflected by other metal. Each subgroup covers one receiver,
// with one pair of packed rows per iteration. The last 16 words are raw
// bit fields, never interpreted as numbers by the file reader.
Record traceVault(vec3 point,vec3 n,uint lane){
    vec3 t=normalize(cross(n,abs(n.z)<.87?vec3(0,0,1):vec3(0,1,0)));
    vec3 b=cross(n,t);
    vec4 moment=vec4(0.);
    uvec2 line[8];
    float weight=0.;
    for(uint k=0;k<8u;k++){
        vec2 tile=vec2(lane&15u,2u*k+(lane>>4u));
        uint seen=0u;
        uint strata=work.samples/256u;
        for(uint j=0;j<strata;j++){
            // Hemi-octahedral projection. Account for the varying solid
            // angle of each texel in the cosine-weighted sky integral.
            vec2 uv=fract(vec2((float(j)+.5)/float(strata),float(j)*.61803398875+.237));
            vec2 a=(tile+uv)*.125-1.;
            vec2 v=vec2(a.x+a.y,a.x-a.y)*.5;
            vec3 w=vec3(v,max(0.,1.-abs(v.x)-abs(v.y)));
            float inv=inversesqrt(dot(w,w));
            vec3 d=(t*v.x+b*v.y+n*w.z)*inv;
            float m=w.z*pow(inv,4.);
            weight+=m;
            if(visible(point,d,120.)){
                vec3 surround=sky(d,env,rig);
                if(work.direct==1u && d.z<-.00001){
                    vec2 uv=((point.xy-point.z/d.z*d.xy)-vec2(36.,0.))/160.+.5;
                    vec3 ground=textureLod(skyA,clamp(uv,vec2(.001),vec2(.999)),0.).rgb;
                    surround=mix(surround,ground,smoothstep(.0,.11,-d.z));
                }
                moment+=vec4(surround,1.)*m;
                seen++;
            }
        }
        // Rounded intermediate coverage. all-clear and
        // all-closed projections remain exact.
        uint bits=(3u*seen+strata/2u)/strata;
        uint field=bits<<(2u*(lane&15u));
        uvec2 rows=subgroupAdd(lane<16u?uvec2(field,0u):uvec2(0u,field));
        line[k]=rows;
    }
    Record value=clearRecord;
    value.mean=subgroupAdd(moment)/subgroupAdd(weight);
    value.x=uintBitsToFloat(uvec4(line[0],line[1]));
    value.y=uintBitsToFloat(uvec4(line[2],line[3]));
    value.z=uintBitsToFloat(uvec4(line[4],line[5]));
    value.l2=uintBitsToFloat(uvec4(line[6],line[7]));
    return value;
}
