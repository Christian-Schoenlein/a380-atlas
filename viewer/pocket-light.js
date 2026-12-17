// The sun and long softboxes come from the aircraft's exhibition scene.
// Both lighting rigs share the original high-dynamic-range afternoon sky.
import * as T from 'three'
import {RectAreaLightUniformsLib} from 'three/addons/lights/RectAreaLightUniformsLib.js'
import {inflate,unbase64} from './decode.js'

function probe(generator,{width,peak,data},ground){
  const rgb=inflate(unbase64(data))
  const pixels=new Uint16Array(width*width*2)
  for(let i=0,j=0;i<rgb.length;){
    for(let k=0;k<3;k++,i++){
      if(i%(3*width)>2)rgb[i]+=rgb[i-3]
      // The exhibition floor replaces the lower hemisphere for the parked jet.
      const light=ground&&i>=rgb.length/2?ground[k]:peak*(rgb[i]/255)**2
      pixels[j++]=T.DataUtils.toHalfFloat(light)
    }
    pixels[j++]=0x3c00
  }
  const map=new T.DataTexture(pixels,width,width/2,T.RGBAFormat,T.HalfFloatType)
  map.flipY=true
  map.magFilter=map.minFilter=T.LinearFilter
  map.needsUpdate=true
  const result=generator.fromEquirectangular(map)
  map.dispose()
  return result.texture
}

function softboxes(cards,origin){
  const rig=new T.Group()
  for(const [position,target,w,h,power,tint]of cards){
    const box=new T.RectAreaLight(new T.Color(...tint),1,w,h)
    box.power=power
    box.up.set(0,0,1)
    box.position.set(...position).sub(origin)
    box.lookAt(new T.Vector3(...target).sub(origin))
    rig.add(box)
  }
  return rig
}

const display=`
  uniform highp sampler3D agx;
  uniform float exposure;
  vec3 film(vec3 light) {
    vec3 encoded=clamp(log2(1.+256.*exposure*max(light,0.))/12.,0.,1.);
    return texture(agx,(.5+31.*encoded)/32.).rgb;
  }
`

// Studio shadow traces the actual tyre contact patches. Fade the floor into
// the existing backdrop towards the horizon and as the observer moves below.
function stage(shadow,uniforms){
  const floor=new T.Scene()
  const mat=new T.ShaderMaterial({
    transparent:true,depthWrite:false,
    uniforms:{...uniforms,shadow:{value:shadow},altitude:{value:1}},
    vertexShader:`
      varying vec2 floorXY;
      void main(){
        floorXY=position.xy;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:display+`
      uniform sampler2D shadow;
      uniform float altitude;
      varying vec2 floorXY;
      void main(){
        float radius=length(floorXY);
        float mask=texture2D(shadow,.5+floorXY/112.).r;
        float falloff=1./(1.+dot(floorXY,floorXY)/1750.);
        float energy=(1.34+2.25*falloff)*mix(.065,1.,mask);
        vec3 carbon=vec3(.058,.080,.110);
        float alpha=(1.-smoothstep(45.,122.,radius))*smoothstep(.0,.1,altitude);
        gl_FragColor=vec4(film(carbon*energy),alpha);
      }`
  })
  const plane=new T.Mesh(new T.PlaneGeometry(254,254),mat)
  plane.position.set(35,0,-.004)
  floor.add(plane)
  return (renderer,camera,z)=>{
    mat.uniforms.altitude.value=z
    renderer.render(floor,camera)
  }
}

export async function lighting(renderer,scene,shift){
  const el=document.getElementById('lightData')
  const data=JSON.parse(el.textContent)
  el.remove()
  const loader=new T.TextureLoader()
  const shadow=await loader.loadAsync('data:image/webp;base64,'+data.shadow)
  shadow.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy())
  const rgb=inflate(unbase64(data.agx))
  const rgba=new Uint8Array(32**3*4)
  for(let i=0,j=0;i<rgb.length;){
    rgba[j++]=rgb[i++];rgba[j++]=rgb[i++];rgba[j++]=rgb[i++];rgba[j++]=255
  }
  const agx=new T.Data3DTexture(rgba,32,32,32)
  agx.magFilter=agx.minFilter=T.LinearFilter
  agx.needsUpdate=true
  const exposure={value:1}
  const uniforms={agx:{value:agx},exposure,floorMap:{value:shadow},parked:{value:0}}
  const floor=stage(shadow,uniforms)
  const generator=new T.PMREMGenerator(renderer)
  const sky=probe(generator,data.sky)
  const parked=probe(generator,data.sky,[.15,.20,.27])
  generator.dispose()
  RectAreaLightUniformsLib.init()
  const origin=new T.Vector3(32,0,7)
  const studio=softboxes(data.stage,origin)
  const section=softboxes(data.section,new T.Vector3())
  const engine=softboxes(data.engine,new T.Vector3(3.2,0,0))
  scene.add(studio,section,engine)
  const key=new T.DirectionalLight(new T.Color(1,.951,.894),1.982)
  const lamp=new T.DirectionalLight(0xfffaf4,0)
  scene.add(key,key.target,lamp)
  key.castShadow=true
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  renderer.shadowMap.autoUpdate=false
  const size=matchMedia('(pointer:coarse)').matches?1024:2048
  key.shadow.mapSize.setScalar(size)
  const sun=new T.Vector3(-.45,-.727,1.13).normalize()
  const bounds=new T.Box3()
  let previous=null
  function render(camera,dir,mode,isolated){
    const flight=isolated?.name==='flight'
    const turbine=isolated?.name.startsWith('engine')
    const whole=mode==='full'&&!isolated
    uniforms.parked.value=Number(whole)
    scene.environment=whole?parked:sky
    section.visible=!isolated&&mode==='cut'
    studio.visible=!turbine
    engine.visible=!!turbine
    scene.environmentRotation.set(Math.PI/2,turbine?0:-T.MathUtils.degToRad(97),0,'YXZ')
    scene.environmentIntensity=turbine ? .531 : flight ? .72 : whole||isolated ? .955 : .735
    exposure.value=2**(flight ? .21 : turbine ? -.78 : whole ? .15 : isolated ? -.04 : section.visible ? .17 : .23)
    lamp.position.copy(dir)
    lamp.intensity=flight ? 2.45 : isolated ? .23 : 0
    key.intensity=turbine ? 0 : isolated ? .944 : 1.982
    // The light stays fixed in aircraft coordinates. Rebuild only when
    // changing geometry, never while orbiting, zooming or moving the slider.
    const pose=isolated?.name||mode
    if(previous!==pose){
      previous=pose
      let r=47
      if(isolated){
        bounds.makeEmpty()
        const points=isolated.userData.support
        bounds.setFromArray(points)
        bounds.getCenter(key.target.position)
        r=bounds.getSize(new T.Vector3()).length()*.51
      }else key.target.position.set(35,0,9)
      studio.position.copy(isolated?key.target.position:origin)
      // A wider rig keeps the farthest parts lit as they separate. Three
      // scales positions but its rectangular emitters need explicit sizes.
      const scale=!isolated&&mode==='parts'?1.9:1
      studio.scale.setScalar(scale)
      studio.children.forEach((box,i)=>{
        box.width=data.stage[i][2]*scale
        box.height=data.stage[i][3]*scale
      })
      engine.position.copy(key.target.position)
      key.position.copy(key.target.position).addScaledVector(sun,2*r)
      Object.assign(key.shadow.camera,{left:-r,right:r,bottom:-r,top:r,near:.5*r,far:3.5*r})
      key.shadow.camera.updateProjectionMatrix()
      key.shadow.bias=-.32/size
      key.shadow.normalBias=1.6*r/size
      const cast=!(flight||turbine||(!isolated&&mode==='parts'))
      key.shadow.intensity=cast ? .88 : 0
      renderer.shadowMap.needsUpdate=cast||!key.shadow.map
    }
    if(whole&&dir.z>0){
      floor(renderer,camera,dir.z)
      renderer.autoClear=false
    }
    renderer.render(scene,camera)
    renderer.autoClear=true
  }
  function tailVisibility(visibility,uv){
    // Simplifying the closed stabilisers makes a few interior ribs protrude.
    // Move only their raster depth behind the outer skin, leaving all model
    // coordinates and the original selection and framing geometry untouched.
    const rib=new Set(data.interior)
    const result=new Uint8Array(visibility.length/2*3)
    for(let i=0,j=0;i<visibility.length;i+=2){
      result[j++]=visibility[i];result[j++]=visibility[i+1]
      const tile=Math.floor(uv[i]*128)+128*Math.floor((1-uv[i+1])*128)
      result[j++]=rib.has(tile)?255:0
    }
    return new T.BufferAttribute(result,3,true)
  }
  function finish(mat){
    mat.onBeforeCompile=shader=>{
      Object.assign(shader.uniforms,uniforms,{separated:shift})
      shader.vertexShader='attribute vec3 visibilityPair;\nvarying vec2 vBaked;\nvarying vec2 vFloor;\n'+shader.vertexShader
      shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvBaked=visibilityPair.xy;')
        .replace('#include <worldpos_vertex>','#include <worldpos_vertex>\nvFloor=.5+(worldPosition.xy-vec2(35.,0.))/112.;')
        .replace('#include <project_vertex>','#include <project_vertex>\ngl_Position.z+=visibilityPair.z*.0015;')
      shader.fragmentShader=display+`
        uniform float separated;
        uniform float parked;
        uniform sampler2D floorMap;
        varying vec2 vBaked;
        varying vec2 vFloor;
      `+shader.fragmentShader
      shader.fragmentShader=shader.fragmentShader.replace('#include <lights_physical_fragment>',`
        #include <lights_physical_fragment>
        #ifdef USE_CLEARCOAT
          // The lacquer atlas shares one shader with bare metal and fabric.
          material.clearcoat*=1.-smoothstep(.23,.41,roughnessFactor);
          material.clearcoat*=1.-smoothstep(.20,.45,metalnessFactor);
          material.clearcoatRoughness=min(1.,.64*roughnessFactor+geometryRoughness);
        #endif
      `).replace('#include <aomap_fragment>',`
        float visible=mix(vBaked.x,vBaked.y,separated);
        float diffuseAO=.065+.935*pow(visible,2.1);
        // Rectangular lights have no built-in shadow test. Use the independent
        // assembly visibility channels to prevent light leaks through cavities.
        reflectedLight.directDiffuse*=diffuseAO;
        reflectedLight.directSpecular*=mix(diffuseAO,sqrt(diffuseAO),.45);
        // The underside picks up less bounced light above the dark regions
        // of the stage. A broad mip averages the footprint of the reflection.
        float down=max(0.,-inverseTransformDirection(normal,viewMatrix).z);
        float bounce=textureLod(floorMap,vFloor,4.).r;
        reflectedLight.indirectDiffuse*=diffuseAO*mix(1.,bounce,.72*down*parked);
        reflectedLight.indirectSpecular*=mix(diffuseAO,sqrt(diffuseAO),.45);
      `).replace('#include <colorspace_fragment>','gl_FragColor.rgb=film(gl_FragColor.rgb);')
    }
  }
  return {render,finish,tailVisibility}
}
