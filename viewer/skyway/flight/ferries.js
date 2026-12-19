import * as T from 'three'
import ground from './coast-common.glsl'
import ferry from './ferries.glsl'

// Illustrated sailings in metres on the same local grid as the buildings.
// Each lane follows the water even where the Hudson curves around the piers.
// Speed in m/s, length in m, phase, number of boats, then the channel.
const sailings=[
  [7.6,94,.22,2,[[-4100,-8440],[-3650,-6300],[-3030,-4200],[-2420,-2940],[-1800,-2410],[-1510,-2150]]],
  [7.6,94,.86,2,[[-1620,-2160],[-2260,-2640],[-2880,-3410],[-3340,-4230],[-3990,-6350],[-4380,-8440]]],
  [12.4,36,.117,4,[[-3250,-1720],[-2740,-1130],[-2390,120],[-2020,2440],[-1850,3800],[-1240,5080],[-865,5500],[-725,5830]]],
  [8.6,32,.291,5,[[2080,12050],[613,9080],[-711,6370],[-1890,4360],[-2220,2770],[-2480,470],[-2820,-710],[-3420,-1960]]],
  [10.8,43,.9,1,[[-2720,1745],[-2570,1620],[-2090,1400],[-1670,1370]]],
  [9.4,35,.49,1,[[-2170,4300],[-1810,3980],[-1500,3540]]],
  [9.2,28,.69,1,[[-2390,3780],[-2130,3900],[-1000,4540]]],
  [7.7,33,.43,1,[[-1920,147],[-2390,241],[-2980,89]]],
  [9.8,56,.328,1,[[-2810,-3618],[-3670,-3720],[-3920,-3440],[-3870,-3190],[-3610,-2740],[-2310,-2080]]],
  [9.3,36,.82,1,[[-3200,-562],[-2880,-880],[-2130,-2050],[-1520,-2320],[-1050,-2100]]],
  [14.2,31,.639,3,[[-1770,-2260],[-970,-2100],[-270,-1390],[587,-1210],[1380,-1120],[1850,-690],[2090,476],[2180,2320],[2610,3320],[2690,3450]]],
  [11.4,26,.739,2,[[2660,3380],[1920,2290],[1900,640],[1710,-610],[1270,-1020],[638,-1130],[-230,-1310],[-920,-1960],[-1150,-2150]]],
  [5.1,153,.22,1,[[-6190,-5100],[-5520,-5230],[-4700,-5980],[-4650,-8110]]],
  [4.3,137,.78,1,[[-5540,-8240],[-5310,-6630],[-5740,-5530],[-6400,-4930]]],
  [5.7,19,.435,2,[[1490,9640],[-260,6710],[-1540,4090],[-1660,2280],[-1930,1280],[-1990,730],[-2330,-900],[-2600,-2080]]]
]

function passages(){
  // Store equidistant samples. The GPU indexes earlier samples for the
  // trail so the wake describes the actual turn, even with playback held.
  const n=512,pixels=new Float32Array(4*n*sailings.length)
  const fleet=[]
  for(const [j,[speed,size,phase,count,track]] of sailings.entries()){
    const points=track.map(([x,y])=>new T.Vector3(x,y,0))
    const path=new T.CatmullRomCurve3(points)
    const length=path.getLength()
    const samples=path.getSpacedPoints(n-1)
    for(let i=0;i<n;i++){
      const p=samples[i]
      const f=samples[Math.min(n-1,i+1)].clone().sub(samples[Math.max(0,i-1)]).normalize()
      pixels.set([p.x,p.y,f.x,f.y],4*(n*j+i))
    }
    for(let i=0;i<count;i++)fleet.push(j,length,speed,phase+i/count,size*(count>2?1-.11*i:1))
  }
  const route=new T.DataTexture(pixels,n,sailings.length,T.RGBAFormat,T.FloatType)
  route.needsUpdate=true
  const geometry=new T.InstancedBufferGeometry()
  const records=new T.InstancedInterleavedBuffer(new Float32Array(fleet),5)
  geometry.instanceCount=records.count
  geometry.setAttribute('course',new T.InterleavedBufferAttribute(records,4,0))
  geometry.setAttribute('size',new T.InterleavedBufferAttribute(records,1,4))
  const positions=[],indices=[]
  // A short, straight bow and deck, a long curved wake behind the stern.
  for(let i=0;i<30;i++){
    const x=i-1
    positions.push(x,-1,0,x,1,0)
    if(i)indices.push(2*i-2,2*i-1,2*i,2*i,2*i-1,2*i+1)
  }
  geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3))
  geometry.setIndex(indices)
  return {route,geometry}
}

export function ferries(uniforms){
  const {route,geometry}=passages()
  const common=`
    const float tau=6.28318530718;
    uniform sampler2D transport;
    uniform float time;
    uniform vec4 climate,solar;
    uniform vec3 sun,skies,structures;
  `+ground+ferry
  const material=new T.ShaderMaterial({
    uniforms:{...uniforms,courseData:{value:route}},side:T.DoubleSide,
    vertexShader:'#define BOAT_VERTEX\n'+common,fragmentShader:common,
    depthWrite:false,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor
  })
  const mesh=new T.Mesh(geometry,material)
  mesh.frustumCulled=mesh.visible=false
  mesh.name='Harbour sailings'
  mesh.renderOrder=10001
  mesh.userData.release=()=>{geometry.dispose();route.dispose();material.dispose()}
  return mesh
}
