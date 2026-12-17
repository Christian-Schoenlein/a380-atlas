import * as T from 'three'
import {unzlibSync} from 'fflate'
import {pose} from '../flight/director.js'

const {lerp, smoothstep} = T.MathUtils
const station = 28.88

async function outlines() {
  const response = await fetch('story/wire.bin')
  if (!response.ok) throw Error('Cross sections unavailable')
  const rows = unzlibSync(new Uint8Array(await response.arrayBuffer()))
  if (!rows.length || rows.length % 16) throw Error('Incomplete line packet')
  const length = rows.length / 8
  const data = new Int16Array(length * 4)
  for (let k = 0; k < 4; k++) {
    let n = 0
    const base = k * 2 * length
    for (let i = 0; i < length; i++) {
      n += rows[base + i] + (rows[base + length + i] << 8)
      data[i * 4 + k] = n
    }
  }
  const buffer = new T.InterleavedBuffer(data, 4)
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.InterleavedBufferAttribute(buffer, 3, 0))
  geometry.setAttribute('family', new T.InterleavedBufferAttribute(buffer, 1, 3))
  return geometry
}

// Each pair of vertices is a measured line in the original aircraft. The last
// step adds the seat backs from the rendered slab at the same station.
export async function makeScan(canvas, pin, fallback) {
  const context = canvas.getContext('webgl2', {alpha:true,antialias:true,preserveDrawingBuffer:true})
  if (!context) throw Error('Use the stills')
  const [lines, picture] = await Promise.all([
    outlines(), new T.TextureLoader().loadAsync('story/station.webp')
  ])
  const renderer = new T.WebGLRenderer({canvas, context, alpha:true})
  const scene = new T.Scene(), camera = new T.PerspectiveCamera()
  renderer.outputColorSpace = T.LinearSRGBColorSpace
  renderer.setClearColor(0, 0)
  const uniforms = {
    sweep:{value:0}, isolate:{value:0}, fade:{value:0},
    exposure:{value:1}, image:{value:picture}
  }
  const material = new T.ShaderMaterial({
    uniforms, transparent:true, depthTest:false, depthWrite:false, blending:T.AdditiveBlending,
    vertexShader:`
      attribute float family;
      uniform float sweep, isolate, fade, exposure;
      varying vec4 ink;
      void main() {
        vec3 p = position * vec3(1., -1., 1.) / 750. + vec3(36., 0., 0.);
        float selected = 1. - step(.002, abs(p.x - 28.88));
        float wing = step(3.5, family) * (1. - step(6.5, family));
        float fuselage = 1. - step(.5, family);
        float highlight = exp(-.61 * abs(sweep - p.x));
        float strength = .062 + .19 * fuselage + .43 * wing + .04 * step(7.5, family);
        strength += .56 * highlight;
        strength = mix(strength, selected * .85, isolate) * (1. - fade);
        vec3 blue = mix(vec3(.39,.66,.97), vec3(.79,.92,1.), highlight);
        ink = vec4(blue, min(1., strength * exposure));
        gl_Position = projectionMatrix * viewMatrix * vec4(p,1.);
      }`,
    fragmentShader:'varying vec4 ink; void main(){ gl_FragColor = ink; }'
  })
  const stack = new T.LineSegments(lines, material)
  // Actual coordinates are decoded by the shader, so the raw integer
  // bounding sphere is not meaningful.
  stack.frustumCulled = false
  stack.renderOrder = 2
  scene.add(stack)
  const slab = new T.Mesh(new T.PlaneGeometry(11.2,11.2), new T.ShaderMaterial({
    uniforms, transparent:true, depthTest:false, depthWrite:false,
    vertexShader:`
      varying vec2 coord;
      void main(){
        coord = uv;
        gl_Position = projectionMatrix * viewMatrix * vec4(28.88,-position.x,position.y+5.42,1.);
      }`,
    fragmentShader:`
      varying vec2 coord;
      uniform sampler2D image;
      uniform float fade;
      void main(){
        vec4 c = texture2D(image,coord);
        c.a *= fade * (1. - smoothstep(.33,.5,abs(coord.x-.5)));
        gl_FragColor = c;
      }`
  }))
  slab.frustumCulled = false
  scene.add(slab)
  const point = new T.Vector3()
  let lost = false
  canvas.addEventListener('webglcontextlost', () => {
    lost = true
    fallback()
  }, {once:true})
  return function render(t) {
    if (lost) return
    const {clientWidth:w, clientHeight:h} = canvas
    if (!w || !h) return
    const scale = Math.min(2.25, devicePixelRatio, Math.sqrt(2280000 / (w*h)))
    const width = Math.round(w * scale), height = Math.round(h * scale)
    if (canvas.width !== width || canvas.height !== height) renderer.setSize(width,height,false)
    const aspect = camera.aspect = w / h
    const narrow = 1 - smoothstep(aspect,1.05,1.78)
    const rotation = smoothstep(t,.04,.68)
    const magnification = smoothstep(t,.12,.72)
    const isolate = smoothstep(t,.44,.69)
    const fade = smoothstep(t,.66,.82)
    const zoom = smoothstep(t,.74,1)
    const start = lerp(116,84,narrow), mid = 13.7 * aspect
    const field = Math.exp(lerp(Math.log(start),Math.log(mid),magnification)) * (1 - .16*zoom)
    pose(camera,{
      aim:[lerp(34.15,station,magnification), -zoom * lerp(.22,.62,narrow), 7.02 - .74*magnification],
      distance:Math.max(87,field * 2.92),
      alt:(.536 - .17*t) * (1-rotation),
      yaw:Math.PI + (1.207 + .915*t) * (1-rotation),
      bank:(-.04-.41*narrow + .15*t) * (1-rotation),
      width:field
    })
    uniforms.sweep.value = lerp(70,station,smoothstep(t,0,.51))
    uniforms.exposure.value = Math.sqrt(height/970) * lerp(.82 * (1-.32*narrow),1.2,magnification)
    uniforms.isolate.value = isolate
    uniforms.fade.value = fade
    stack.visible = fade < 1
    slab.visible = fade > 0
    renderer.render(scene,camera)
    pin.hidden = t <= .78
    if (!pin.hidden) {
      point.set(station,-2.903,5.726).project(camera)
      pin.style.left = (point.x+1)*50 + '%'
      pin.style.top = (1-point.y)*50 + '%'
      pin.style.opacity = smoothstep(t,.78,.9)
    }
  }
}
