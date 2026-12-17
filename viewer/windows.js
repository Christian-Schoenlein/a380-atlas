// Outward light through each pressure pane. Combine the two coordinates on
// the oval with the two coordinates of the live eye in the local hemisphere.
// The inner cabin can then unload at distance without leaving a white void.
import * as T from 'three'
import {block} from './library.js'
import {unbase64} from './decode.js'

const options=window.LIGHT_TUNE||{}

export function windowSites(lib,g,d){
  if(d.alpha!==2||d.finish[0]!==12||d.finish.length<1000||options.panes===false)return false
  const frames=lib.stage.radiance.meta?.panes?.panes
  if(!frames)return false
  const n=d.finish.length,sites=new Float32Array(n*3),slopes=new Float32Array(n*2)
  let current=0
  for(let i=0;i<n;++i){
    const j=i*3,x=d.position[j],z=d.position[j+2],sign=Math.sign(d.position[j+1])
    let count=0
    while(count<frames.length){
      const f=frames[current]
      if(f[6]===sign&&Math.abs(x-f[0])<.17&&Math.abs(z-f[1])<.20)break
      count++
      current=(current+1)%frames.length
    }
    if(count===frames.length)return false
    const f=frames[current]
    sites[j]=.5+(x-f[0])*f[2]
    sites[j+1]=.5+(z-f[1])*f[3]
    sites[j+2]=current
    slopes[2*i]=f[4]
    slopes[2*i+1]=f[5]
  }
  g.setAttribute('paneSite',new T.BufferAttribute(sites,3))
  g.setAttribute('paneSlope',new T.BufferAttribute(slopes,2))
  return true
}

async function makeField(key,f){
  const payload=unbase64(await block('cabin-pane-'+key))
  const src=URL.createObjectURL(new Blob([payload],{type:'image/webp'}))
  try{
    const img=new Image()
    img.src=src
    await img.decode()
    if(img.naturalWidth!==f.w||img.naturalHeight!==f.h)throw Error('Incorrect pressure window field')
    const texture=new T.Texture(img)
    texture.flipY=false
    texture.generateMipmaps=false
    texture.minFilter=T.LinearFilter
    texture.needsUpdate=true
    return texture
  }finally{URL.revokeObjectURL(src)}
}

export class WindowLight {
  constructor(stage){
    this.stage=stage
    this.key=null
    this.u={windowLight:{value:null},windowShape:{value:new T.Vector4()}}
  }
  set(state,id){
    const meta=this.stage.radiance.meta.panes
    // At arm's length the real seats and reveals are resident.
    const use=meta&&state.full&&state.outside&&!state.opened&&!this.stage.seated&&options.panes!==false
    const scene=({'42':'01','43':'24','50':'24','48':'01','22':'01','26':'01','21':'02'})[id]||id
    const slot=use&&this.stage.radiance.small&&meta.fields[scene+'-small']?scene+'-small':scene
    const field=use&&meta.fields[slot]
    const key=field&&Math.max(field.w,field.h)<=this.stage.renderer.capabilities.maxTextureSize?slot:null
    if(key===this.key)return this.task
    this.key=key
    this.u.windowLight.value?.dispose()
    this.u.windowLight.value=null
    if(!key)return this.task=null
    this.u.windowShape.value.set(field.nx,field.nz,field.side,field.cols)
    const task=this.task=makeField(key,field).then(texture=>{
      if(this.task!==task)texture.dispose()
      else this.u.windowLight.value=texture
    })
    return task
  }
  install(shader){
    Object.assign(shader.uniforms,this.u)
    const pass='centroid varying vec3 vPane; centroid varying vec2 vSlope;\n'
    shader.vertexShader=pass+'attribute vec3 paneSite; attribute vec2 paneSlope;\n'+shader.vertexShader
      .replace('#include <begin_vertex>','#include <begin_vertex>\nvPane=paneSite;vSlope=paneSlope;')
    shader.fragmentShader=pass+`
      uniform highp sampler2D windowLight;
      uniform vec4 windowShape;
      vec3 interiorLight(vec3 look, float s){
        vec3 ex=normalize(vec3(1.,vSlope.x,0.));
        vec3 ez=normalize(s*vec3(vSlope.x,-1.,vSlope.y));
        vec3 ey=s*cross(ez,ex);
        vec3 d=look*mat3(ex,ey,ez);
        vec2 st=.5+.5*vec2(d.x+d.y,d.x-d.y)/max(dot(abs(d),vec3(1.)),.001);
        float index=floor(vPane.z+.5),n=windowShape.z;
        vec2 tile=vec2(mod(index,windowShape.w),floor(index/windowShape.w));
        vec2 site=clamp(vPane.xy,0.,1.)*(windowShape.xy-1.);
        vec2 pitch=n/vec2(textureSize(windowLight,0));
        vec2 addr=(tile*windowShape.xy+floor(site)+clamp(st,.501/n,1.-.501/n))*pitch;
        vec2 mixUV=fract(site);
        vec3 a=mix(texture2D(windowLight,addr).rgb,texture2D(windowLight,addr+vec2(pitch.x,0.)).rgb,mixUV.x);
        vec3 b=mix(texture2D(windowLight,addr+vec2(0.,pitch.y)).rgb,texture2D(windowLight,addr+pitch).rgb,mixUV.x);
        return (exp2(15.*mix(a,b,mixUV.y))-1.)/1024.;
      }
    `+shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec3 travel=normalize(vec3(vec4(isOrthographic?vec3(0.,0.,-1.):-vViewPosition,0.)*viewMatrix));
      float sidePane=sign(vSurface.y);
      if(dot(travel,sidePane*vec3(vSlope.x,-1.,vSlope.y))>0.){
        // Composite behind the live dielectric before AgX and progressive
        // accumulation. The first, multiplicative layer has the same tint.
        vec3 roomLight=interiorLight(travel,sidePane)*vRelief.rgb;
        outgoingLight=mix(roomLight,outgoingLight,diffuseColor.a);
        diffuseColor.a=1.;
      }
      #include <opaque_fragment>`)
  }
}
