// Instrument CPU entry/return on each relevant WebGL and JS frame boundary.
// Use only in timing runs, to separate driver stalls from scene updates.
export function trace({salt=0,light=false}={}){
  const gl=WebGL2RenderingContext.prototype
  const trace=window.__diagnosis={gaps:[],activity:[],phases:[],calls:[],parallel:null}
  const now=()=>performance.now()
  const drawEvents=['getExtension','texSubImage2D','texSubImage3D','texImage2D','texImage3D','generateMipmap',
    'bufferData','readPixels','createProgram','compileShader','linkProgram','getActiveUniform','getAttribLocation',
    'getUniformLocation','getProgramInfoLog','getShaderInfoLog','getShaderParameter','getProgramParameter',
    'clientWaitSync','getActiveAttrib','finish','getError','flush','drawElements','drawArrays','drawElementsInstanced']
  const records=trace.programs=[]
  const sources=new WeakMap(),programs=new WeakMap()
  const attach=gl.attachShader,source=gl.shaderSource
  gl.shaderSource=function(shader,code){
    const flags=['#define USE_MAP','#define USE_INSTANCING','#define USE_ALPHATEST','#define USE_MORPHTARGETS',
      'hullBricks','coatings','cabinOrigin','vHome','studyRow','exhibitOrigin','serviceGrid','windowLight',
      'flightLamps','cabinGrid','apron','metalVisibility','gl_FragDepth','screenUV','#define TRACKING','#define ACCUMULATE','#define DEVELOP']
    sources.set(shader,[code.length,code.match(/#define SHADER_TYPE (\S+)/)?.[1]||'',
      flags.filter(f=>code.includes(f)).map(f=>f.replace('#define USE_','')).join(' ')])
    return source.call(this,shader,code)
  }
  gl.attachShader=function(program,shader){
    if(!programs.has(program)){
      const row={created:now(),pass:badge(),attributes:[]}
      records.push(row);programs.set(program,row)
    }
    programs.get(program).attributes.push(sources.get(shader))
    return attach.call(this,program,shader)
  }
  if(salt){
    const original=gl.shaderSource
    const noise=(1+salt*2e-7).toFixed(8)
    gl.shaderSource=function(shader,code){
      if(code.includes('pc_fragColor')&&code.includes('void main()')){
        const end=code.lastIndexOf('}')
        code=code.slice(0,end)+'\n pc_fragColor.rgb*='+noise+';\n'+code.slice(end)
      }
      return original.call(this,shader,code)
    }
  }
  const badge=()=>document.getElementById('aircraft')?.dataset.stream
  const counts={}
  for(const name of light?['getExtension','compileShader','getProgramInfoLog']:drawEvents){
    const original=gl[name]
    if(!original)continue
    gl[name]=function(...args){
      const start=now()
      const v=original.apply(this,args)
      const stop=now()
      if(name==='getExtension'&&args[0]==='KHR_parallel_shader_compile')trace.parallel=!!v
      counts[name]=(counts[name]||0)+1
      if(name==='getProgramInfoLog'){
        const rec=programs.get(args[0])
        if(rec)Object.assign(rec,{use:start,ms:stop-start,state:badge()})
      }
      if(stop-start>=5)trace.calls.push([start,name,Math.round(stop-start),args[1]?.byteLength||args[0]?.byteLength||0,badge(),args.at(-1)?.width||0,args.at(-1)?.height||0])
      return v
    }
  }
  const raf=requestAnimationFrame.bind(window)
  let last=0,start=0,lastState
  function report(t){
    const wall=now(),flag=badge()
    if(t-last>28||lastState!==flag||(counts.compileShader||counts.getProgramParameter)>0)
      trace.gaps.push([Math.round(t),Math.round(t-last),Math.round(wall-start),Math.round(wall-t),flag,
        counts.compileShader||0,counts.getProgramParameter||0,counts.getActiveUniform||0,counts.bufferData||0,counts.drawElements||0])
    last=t;start=wall;lastState=flag
    for(const n of Object.keys(counts))counts[n]=0
    raf(report)
  }
  raf(report)
  window.requestAnimationFrame=cb=>raf(t=>{
    const a=now()
    const result=cb(t)
    const b=now()
    if(b-a>=8)trace.activity.push([Math.round(a),Math.round(b-a),cb.name||cb.toString().slice(0,42),badge()])
    return result
  })
  addEventListener('skyway:stream',e=>trace.phases.push([now(),e.detail?.phase]))
}
