import * as T from 'three'
import {artwork} from '../flight/print.js'

const vertexShader = /* glsl */ `
attribute vec4 finish;
attribute float mask;
varying vec3 vNormal, vPosition, vEye;
varying vec2 vUV;
varying vec4 vFinish;
varying float vMask;
void main(){
    vec4 p = vec4(position, 1.);
    vec3 n = normal;
    #ifdef USE_INSTANCING
        p = instanceMatrix * p;
        n = mat3(instanceMatrix) * n;
    #endif
    vNormal = n;
    vPosition = p.xyz;
    vEye = (cameraPosition-(modelMatrix*p).xyz)*mat3(modelMatrix);
    vUV = uv;
    vFinish = finish;
    vMask=mask;
    gl_Position = projectionMatrix * modelViewMatrix * p;
}
`

// The clipping rule runs in the original aircraft frame for both half-shells.
// The same surface carries an assembled and a free-standing visibility bake.
const fragmentShader = /* glsl */ `
uniform sampler2D paint, transport;
uniform float edge, side, opening, apart, rule, cabin;
uniform vec4 climate;
uniform vec3 skyGain, sunDirection, sunlight;
varying vec3 vNormal, vPosition, vEye;
varying vec2 vUV;
varying vec4 vFinish;
varying float vMask;
float sq(float a){ return a*a; }
vec3 sliceAt(vec2 xy, float layer){
    vec2 offset=vec2(mod(layer,7.),floor(layer/7.));
    return texture2D(transport,(offset+xy)/vec2(7.,8.)).rgb;
}
vec3 irradiance(vec3 x){
    vec3 st=clamp((x-vec3(2.,-3.5,5.08))*(72./7.),vec3(.5),vec3(575.5,71.5,55.5));
    float l=st.z-.5;
    vec2 uv=st.xy/vec2(576.,72.);
    vec3 q=mix(sliceAt(uv,floor(l)),sliceAt(uv,ceil(l)),fract(l));
    return q*q;
}
void main(){
    vec3 p=vPosition;
    float y=p.y*side;
    if(rule==5. && vMask>1.5 && (apart>.03 || (opening>.5 && y>0. && p.x>edge))) discard;
    if (opening>0. && p.x>edge) {
        bool peel = ((abs(rule)==1. || abs(rule)==8.) && sign(rule)==side) ||
                    (rule==2. && y>1.16) ||
                    (rule==3. && y>0.) ||
                    (rule==4. && y>1.455) ||
                    (y>.0 && vMask>.45 && vMask<1.5);
        if (peel && (opening>=1. || opening>fract(52.982 * fract(dot(gl_FragCoord.xy, vec2(.06711056,.00583715)))))) discard;
    }
    vec3 n=normalize(abs(rule)==8. ? cross(dFdx(p),dFdy(p)) : vNormal);
    vec3 v=normalize(vEye);
    if(dot(n,v)<0.)n=-n;
    vec3 base=texture2D(paint,vUV).rgb;
    float rough=vFinish.z, metal=vFinish.w;
    float occ=mix(vFinish.x,vFinish.y,apart);
    float ao=.028+.972*pow(occ,1.86);
    vec3 r=reflect(-v,n);
    float nv=clamp(dot(n,v),0.,1.);
    vec3 sun=normalize(vec3(-.6,-.62,.68));
    if(climate.x>0.)sun=normalize(mix(sun,sunDirection,climate.x));
    float ns=max(0.,dot(n,sun));
    float hemi=n.z*.5+.5;
    vec3 sky=mix(vec3(.32,.33,.41),vec3(.62,.85,1.21),hemi);
    vec3 fill=sky+vec3(1.,.876,.69)*ns*1.35;
    vec3 env=mix(vec3(.36,.34,.31),vec3(.59,.79,1.12),smoothstep(-.28,.27,r.z));
    float band=1./(1.+sq((r.z-.52)/(.078+.25*rough)));
    float gleam=pow(max(0.,dot(r,sun)),mix(105.,5.,rough));
    env+=vec3(1.,.939,.825)*(band*(3.3-2.5*rough)+gleam*4.);
    // Keep the installed aisle lamps and luminous screens separate from
    // the exterior illumination entering through the window apertures.
    vec3 gain=vec3(1.);
    if(climate.x>0.) {
        gain=mix(gain,skyGain*.71+sunlight*.078+vec3(.39,.46,.82)*climate.w,climate.x);
        fill*=gain;
        env*=gain;
    }
    vec3 emission=vec3(0.);
    if(cabin>0.) {
        vec3 probe=irradiance(p+n*.115);
        float skyVis=(side<0. ? probe.r : probe.b);
        float lamp=probe.g;
        float z=p.z-(p.z>7.81 ? 7.90 : 5.15);
        float beams=smoothstep(.15,1.34,z);
        float rim=sq(1.-nv)*smoothstep(.88,1.3,z);
        float window=.32+.68*max(0.,side*n.y);
        float top=.4+.6*max(0.,n.z);
        vec3 amber=vec3(1.,.61,.267);
        vec3 daylight=vec3(.56,.77,1.16)*gain;
        vec3 indoor=vec3(.123,.14,.174)
             +daylight*(.026+window*skyVis*.83+rim*.22)
             +amber*(.06+lamp*top*2.7+.26*beams);
        fill=mix(indoor,.62*fill+.45*indoor,apart);
        env=env*(.2+.49*skyVis+.36*apart)+amber*lamp*(.65+1.5*band);
        if(cabin==1.25 || cabin==2.25) {
            float aisle=cabin>1.5 ? .975 : 1.31;
            float line=abs(z-2.37)+abs(abs(p.y)-aisle)*.47;
            emission=vec3(1.,.46,.125)*1.32/(1.+sq(line/.105));
        }
    }
    if(cabin<0.) {
        float height=smoothstep(3.,4.95,p.z);
        vec3 lamp=vec3(1.,.72,.43)*(.26+.82*height);
        float under=smoothstep(3.12,3.54,p.z);
        if(cabin==-2.) {
            float h=fract((p.z-3.04)*1.045);
            lamp=vec3(1.,.55,.245)*(.23+.88*h);
            under=.42+.58*h;
        }
        vec3 indoor=vec3(.29,.44,.69)*(.71+.51*max(0.,side*n.y)) + lamp;
        fill=mix(indoor*(.42+.58*under),fill,apart);
        env=mix(.72*env+lamp*.24,env,apart);
    }
    if(vMask>1.5 && rule!=5.) emission+=vMask>2.5 ? base*2.7+vec3(.007,.018,.036) : vec3(3.2,1.83,.56);
    if(abs(rule)==1.) {
        float cove=min(abs(p.z-6.57),abs(p.z-9.36));
        vec3 liners=vec3(.37,.45,.57)*gain+vec3(1.,.58,.29)*(.64/(1.+sq(cove/.29)));
        fill=mix(liners,fill*.82,apart);
    }
    vec3 spec=mix(vec3(.037),base,metal);
    spec+=max(vec3(.0),vec3(1.-rough)-spec)*pow(1.-nv,5.);
    vec3 color=base*fill*(1.-metal*.9)*ao+env*spec*mix(1.,.48,rough)*ao+emission;
    // A soft highlight shoulder keeps warm fittings below display white.
    color=color*(1.16+.19*color)/(1.+.68*color+.185*color*color);
    gl_FragColor=sRGBTransferOETF(vec4(color,1.));
}
`

const rules={trimL:-1,trimR:1,bodyL:-8,bodyR:8,LDpanels:-1,
    Mroof:2,Uroof:2,Uduct:3,Mduct:3,CCroof:3,crew:4,hold:5}
const cabins={main:1,upper:2,Mroof:1.25,Uroof:2.25,stairs:1,spiral:1,pilot:1,flight:1,crew:-2,hold:-1,LDroof:-1,LDpanels:-1,CCroof:-2}

function decodeModel(base,signal){
    return new Promise((resolve,reject)=>{
        signal?.throwIfAborted()
        const worker=new Worker(base+'decks-worker.js')
        function stop(){
            signal?.removeEventListener('abort',cancel)
            worker.terminate()
        }
        function cancel(){stop();reject(signal.reason)}
        signal?.addEventListener('abort',cancel)
        worker.onerror=e=>{stop();reject(new Error(e.message||'Deck decoder unavailable'))}
        worker.onmessage=({data})=>{
            stop()
            if(data.error)reject(new Error(data.error))
            else resolve(data.parts)
        }
        worker.postMessage(base)
    })
}

function geometry({p,index,norm,uv,mask,finish,low,min,max}){
    const g=new T.BufferGeometry()
    g.setIndex(new T.BufferAttribute(index,1))
    g.setAttribute('position',new T.BufferAttribute(p,3))
    g.setAttribute('normal',new T.BufferAttribute(norm,3,true))
    g.setAttribute('uv',new T.BufferAttribute(uv,2))
    g.setAttribute('mask',new T.BufferAttribute(mask,1))
    g.setAttribute('finish',new T.BufferAttribute(finish,4,true))
    g.userData.low=low
    g.boundingBox=new T.Box3(new T.Vector3(...min),new T.Vector3(...max))
    g.boundingSphere=g.boundingBox.getBoundingSphere(new T.Sphere())
    return g
}

// Full upholstery, headrests and tray fittings share vertices with the
// distant view. Only the index range changes when a row is close enough.
function setRange(renderer,scene,camera,geometry){
    const low=geometry.userData.low
    const m=camera.matrixWorldInverse.elements
    const centre=this.isInstancedMesh ? this.boundingSphere : geometry.boundingSphere
    const eye=depthPoint.copy(centre.center).applyMatrix4(this.matrixWorld)
    const z=camera.isOrthographicCamera ? 1 : Math.max(1,-(m[2]*eye.x+m[6]*eye.y+m[10]*eye.z+m[14]))
    const pixels=renderer.domElement.height*camera.projectionMatrix.elements[5]/(2*z)
    const near=pixels>(geometry.drawRange.start===0 ? 59 : 50)
    geometry.setDrawRange(near ? low : 0, near ? geometry.index.count-low : low)
}
const depthPoint=new T.Vector3()

export async function loadDecks({base,signal,lighting}){
    signal?.throwIfAborted()
    async function texture(file){
        const res=await fetch(base+file,{signal})
        if(!res.ok)throw Error('Missing deck texture '+file+' ('+res.status+')')
        return artwork(await res.blob(),signal)
    }
    const assets=await Promise.allSettled([
        decodeModel(base,signal),texture('deck.webp'),texture('light.webp')
    ])
    const failure=assets.find(a=>a.status==='rejected')
    if(failure){
        for(const item of assets.slice(1))item.value?.dispose()
        throw failure.reason
    }
    const [parts,paint,volume]=assets.map(a=>a.value)
    paint.colorSpace=T.SRGBColorSpace
    volume.generateMipmaps=false
    volume.minFilter=T.LinearFilter
    const groups={},materials={},panels=[]
    const shared={transport:{value:volume},paint:{value:paint},edge:{value:75},side:{value:-1},opening:{value:0},apart:{value:0}}
    for(const field of ['climate','skyGain','sunDirection','sunlight'])
        shared[field]=lighting?.[field]||{value:field==='climate'?new T.Vector4(0,0,0,0):new T.Vector3()}
    function update({cut=75,side=-1,openness=0,spread=0}){
        shared.edge.value=cut
        shared.side.value=side
        shared.opening.value=openness
        shared.apart.value=Math.min(1,spread*3)
        for(const {mesh,sign,front} of panels){
            mesh.visible=openness<1 || sign!==side || cut>=front
        }
    }
    function dispose(){
        paint.dispose()
        volume.dispose()
        for(const material of Object.values(materials))material.dispose()
        for(const group of Object.values(groups)){
            for(const mesh of group.children){
                mesh.geometry.dispose()
                if(mesh.isInstancedMesh)mesh.dispose()
            }
        }
    }
    if(signal?.aborted){dispose();signal.throwIfAborted()}
    for(const part of parts){
        const {key,poses}=part
        const rule=rules[key]||0
        if(!groups[key]){
            const group=groups[key]=new T.Group()
            group.name=key
            materials[key]=new T.ShaderMaterial({vertexShader,fragmentShader,side:T.DoubleSide,
                uniforms:{...shared,rule:{value:rule},cabin:{value:cabins[key]||0}}})
        }
        const g=geometry(part)
        const mesh=poses ? new T.InstancedMesh(g,materials[key],poses.length+1) : new T.Mesh(g,materials[key])
        mesh.name=key
        if(poses){
            const m=new T.Matrix4()
            mesh.setMatrixAt(0,m)
            poses.forEach((pose,i)=>mesh.setMatrixAt(i+1,m.fromArray(pose)))
            mesh.computeBoundingSphere()
        }
        if(part.low){
            mesh.onBeforeRender=setRange
            g.setDrawRange(0,part.low)
        }
        if(Math.abs(rule)===1 || Math.abs(rule)===8){
            panels.push({mesh,sign:Math.sign(rule),front:part.min[0]})
        }
        groups[key].add(mesh)
    }
    return {groups,update,dispose}
}

// Match both the single and instanced vertex inputs on a three-vertex sample.
export function deckLayouts(){
    const sample=geometry({p:new Float32Array(9),index:new Uint16Array([0,1,2]),norm:new Int8Array(9),
      uv:new Float32Array(6),mask:new Uint8Array(3),finish:new Uint8Array(12),min:[0,0,0],max:[0,0,0]})
    const material=()=>new T.ShaderMaterial({vertexShader,fragmentShader,side:T.DoubleSide})
    return [new T.Mesh(sample,material()),new T.InstancedMesh(sample,material(),1)]
}
