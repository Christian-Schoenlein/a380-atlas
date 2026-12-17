// The stationary rig is sampled around the full circle. An independent
// moving coordinate follows the shadows between individual platforms.
import * as T from 'three'
import {block} from './library.js'
import {unbase64} from './decode.js'
import {unpackAsync} from './transfer.js'

const options=window.LIGHT_TUNE||{}

async function field(meta,file){
  const side=meta.tiles*meta.width
  const raw=await unpackAsync(unbase64(await block(file)),0,'foils',[side,meta.depth])
  const texture=new T.Data3DTexture(raw,side,side,meta.depth)
  texture.minFilter=texture.magFilter=T.LinearFilter
  texture.needsUpdate=true
  return texture
}

export async function bladeField({foils,drums}){
  if(!foils||options.foils===false)return null
  const tables=[foils,drums]
  const raw=await Promise.all(tables.map((meta,i)=>meta&&(i===1?options.drums:options.rotating)!==false
       ?field(meta,i?'exhibit-drum-37':'exhibit-foil-37'):null))
  const rows={}
  for(const [i,tex] of raw.entries())if(tex){
    for(const name in tables[i].rows)rows[name]=tables[i]
  }
  return {rows,raw,dispose(){for(const tex of raw)tex?.dispose()}}
}

const direction=`
  uniform highp sampler3D foilField;
  uniform vec4 foilProfile,foilTaper,foilArc,foilGrid,foilMix;
  uniform float foilPhase;

  vec3 foilTap(float k,vec2 cell,float chord){
    float tiles=foilGrid.w;
    vec3 origin=vec3(mod(k,tiles)*foilGrid.z,floor(mod(k/tiles,tiles))*foilGrid.z,
                     floor(k/(tiles*tiles))*foilGrid.x);
    vec3 code=texture(foilField,(origin+vec3(cell,chord)+.5)/vec3(textureSize(foilField,0))).rgb;
    float mean=(exp2(code.r*(255./26.))-1.)/32.;
    float g=(code.b*255.-64.)/92.,t=(code.g*255.-64.)/82.;
    return mean*max(vec3(0.),1.+vec3(t-.5*g,g,-t-.5*g));
  }

  vec4 foilRead(float position,float mask,vec3 q,float side,vec2 cell){
    float arcs=foilArc.y;
    float stride=round(2.*PI/foilTaper.z)/arcs;
    float i=floor(position/stride);
    if(position<floor((i+.5)*stride)+.5)i-=1.;
    float first=floor((i+.5)*stride)+.5;
    float progress=saturate((position-first)/(floor((i+1.5)*stride)+.5-first));
    float a=mod(i,arcs),b=mod(i+1.,arcs);
    mask*=smoothstep(-.50,-.22,q.z);
    q.z=max(.0001,q.z+.31);
    q/=abs(q.x)+abs(q.y)+q.z;
    vec2 uv=clamp(.5*foilGrid.z*(vec2(q.x-q.y,q.x+q.y)+1.)-.5,0.,foilGrid.z-1.);
    float height=foilGrid.y;
    vec2 st=saturate(cell)*(foilGrid.xy-1.);
    float edge=min(st.y,height-1.0001);
    float start=foilArc.x+side*arcs*height+floor(edge);
    float lo=start+a*height,hi=start+b*height;
    vec3 L=mix(foilTap(lo,uv,st.x),foilTap(lo+1.,uv,st.x),fract(edge));
    vec3 H=mix(foilTap(hi,uv,st.x),foilTap(hi+1.,uv,st.x),fract(edge));
    return vec4(mix(L,H,progress),mask);
  }

  vec4 drumReturn(vec3 p,vec3 n,vec3 ray,vec3 er,vec3 et){
    float t=(p.x-foilProfile.x)/foilProfile.y;
    float height=length(p.yz)-foilProfile.z-.0021-foilTaper.x*t;
    float mask=smoothstep(-.023,-.010,height)*smoothstep(.42,.91,dot(er,n));
    if(mask<=.0)return vec4(0.);
    bool hot=foilArc.w>.5;
    float u=saturate(.5+t+.32*(hot?.049:.078));
    float off=foilTaper.w*((u-.5)*(hot?.46:.335)+(hot?.31:.132)*sin(PI*u));
    float angle=(atan(p.z,p.y)+PI*.5)/foilTaper.z-off;
    float gap=fract(angle-.5-foilPhase*round(2.*PI/foilTaper.z));
    float start=t*.397+(hot?.721:.253);
    vec2 cell=vec2((start-.048)/.904,(gap-.096)/.808);
    vec3 axis=normalize(er-vec3(foilTaper.x/foilProfile.y,0.,0.));
    vec3 q=vec3(dot(ray,cross(et,axis)),dot(ray,et),dot(ray,axis));
    return foilRead(angle-gap,mask,q,0.,cell);
  }

  vec4 foilReturn(vec3 p,vec3 n,vec3 ray){
    vec3 er=normalize(vec3(0.,p.yz));
    vec3 et=vec3(0.,-er.z,er.y);
    if(foilMix.x>.5)return drumReturn(p,n,ray,er,et);
    float face=dot(n,et),side=face<0.?-1.:1.;
    float hand=foilTaper.w,stepAngle=foilTaper.z;
    bool hot=foilArc.w>.5;
    float raw=(p.x-foilProfile.x)/foilProfile.y;
    float r=length(p.yz);
    vec2 span=foilProfile.zw+raw*foilTaper.xy;
    float v=(r-span.x)/(span.y-span.x);
    if(v<-.035||v>1.035)return vec4(0.);
    v=saturate(v);
    float cut=mix(1.,hot?.839:.727,v)+.048*sin(PI*v);
    float lean=(hot?.049:.078)*(v*v-.32)+.03*sin(PI*v);
    float thick=min(foilProfile.y*.089,stepAngle*r*(hot?.073:.056))*(1.-.50*v);
    float u=.5+(raw-lean)/cut;
    float skin=2.597*sqrt(saturate(u))*(1.-saturate(u))*side*thick;
    u+=skin*hand*.44/(foilProfile.y*cut);
    if(u<-.045||u>1.045)return vec4(0.);
    float slope=hot?.46-.112*v:.335+.275*v;
    float bow=(hot?.31:.132)*(1.-.28*v);
    float off=hand*((u-.5)*slope+bow*sin(PI*u)+(hot?.06:-.049)*sin(2.*PI*v));
    float position=(atan(p.z,p.y)+PI*.5-skin/r)/stepAngle-off;
    vec3 axis=normalize(et-vec3(hand*foilArc.z,0.,0.))*side;
    vec3 q=vec3(dot(ray,cross(er,axis)),dot(ray,er),dot(ray,axis));
    float mask=smoothstep(.04,.25,abs(face))*(1.-smoothstep(.77,.94,abs(dot(n,er))));
    return foilRead(position,mask,q,side>0.?1.:0.,(vec2(u,v)-.048)/.904);
  }
`

export function installFoil(shader,exhibit,name){
  const meta=exhibit.foil.rows[name]
  const values=meta.rows[name]
  const disc=+name.endsWith('seal lands')
  const shaft=name.slice(0,2)
  Object.assign(shader.uniforms,{
    foilField:{get value(){return exhibit.foil?.raw[disc]??null}},
    foilPhase:{get value(){return exhibit.stage.rotor?.spin[shaft]??0}},
    foilProfile:{value:new T.Vector4(...values[0])},foilTaper:{value:new T.Vector4(...values[1])},
    foilArc:{value:new T.Vector4(...values[2])},
    foilGrid:{value:new T.Vector4(meta.chord,meta.span,meta.width,meta.tiles)},
    foilMix:{value:new T.Vector4(disc,disc?(options.drumFit??.70):(options.bladeFit??.81),
        disc?(options.drumGain??1.08):(options.bladeGain??1.26),options.foilCut??1)}
  })
  shader.fragmentShader=shader.fragmentShader.replace('#include <common>',chunk=>chunk+'\n'+direction)
    .replace('/* blade reflections */',`
       if(exhibitMode==37.){
         vec4 cap=foilReturn(vSurface,worldN,wi);
         float confidence=cap.w*foilMix.y;
         reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,cap.rgb*brdf*foilMix.z,confidence);
         reflectedLight.directSpecular*=1.-confidence*foilMix.w;
       }`)
}
