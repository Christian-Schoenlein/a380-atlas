import {readFile} from 'node:fs/promises'
import path from 'node:path'
import {inflateSync} from 'node:zlib'
import {transform} from 'esbuild'

// Only projection parameters. The actual catalogue, renderer and reflection
// data can arrive later. All guide IDs come from this same aircraft build.
export function studyIndex(data){
  const plates={}
  const moving=new Set([...data.rotor.scenes,...data.travel.scenes,'50'])
  const rounded=x=>+x.toFixed(7)
  for(const [scene,{cameras}] of Object.entries(data.scenes)){
    for(const [i,{world,focus,lens,ortho,sx,sy}] of cameras.entries()){
      const id=scene+'-'+String(i+1).padStart(2,'0')
      const width=ortho||Math.hypot(...focus.map((v,j)=>v-world[12+j]))*36/lens
      const room=!ortho&&width<15.2&&!(moving.has(scene)&&width>4.5)
      const wide=width>38&&scene!=='04'&&scene!=='45'
      const plan=scene==='21'&&ortho&&Math.abs(world[10])>.999999
      plates[id]=plan?[3,ortho,data.dimensions.Length.metres,data.dimensions.Span.metres]:
        [room?1:wide?2:0,ortho?0:rounded(36/lens),...(sx||sy?[rounded(sx),rounded(sy)]:[])]
    }
  }
  for(const [kind,poses] of [['sit',data.eyes],['bed',data.beds.eyes]]){
    for(const [key,pose] of Object.entries(poses))plates[kind+'-'+key]=[1,rounded(36/pose.lens)]
  }
  plates['walk-0']=[1,36/16.7]
  return plates
}

// Emitted inline, before the renderer. The same decoded mask stays mounted
// when the live camera takes over, even on an orientation change.
function install(plates){
  const placeEarly=(key,layer)=>{
    const [kind,focal,sx=0,sy=0]=plates[key]
    const w=innerWidth,h=innerHeight,a=w/h
    const spare=Math.min(.84,Math.max(.47,1-(w<690?188:227)/h))
    const fit=kind===1?(a<1?Math.max(.69,.875*a):1):Math.max(1,a*(kind===2?.445:.575)/spare)
    let width=w/Math.min(fit,focal?2*a*Math.tan(105*Math.PI/360)/focal:Infinity)
    const offset=key==='walk-0'?.033:kind===1?.014:w<690?.041:.056
    let x=w/2+sx*(width-w/fit),y=h*(.5-offset)-sy*(width-w/fit)
    if(kind===3){
      // In the web edition the view modes live inside a closed dialog.
      const bottom=document.getElementById('navigation').getBoundingClientRect().top
      width=focal*Math.min(w*.88/sx,bottom*.90/sy)
      x=w/2
      y=bottom/2
    }
    Object.assign(layer.style,{width:width+'px',left:x+'px',top:y+'px'})
  }
  let current,pending,clear
  // Decode immediately, including during a warm view change. If the
  // draft arrives before the delay ends it needs its cover right away.
  window.addEventListener('skyway:stream',e=>{
    if(e.detail.phase==='preview')current?.show?.()
  })
  const surface=document.getElementById('study')
  const layer=surface.firstElementChild
  function reposition(){
    if(current)current.place(current.key,layer)
  }
  window.addEventListener('resize',()=>{if(current)requestAnimationFrame(reposition)})
  window.__a380Study=(key,place=placeEarly,delay=0)=>{
    if(key&&current?.key===key){
      current.place=place
      reposition()
      return
    }
    clearTimeout(clear)
    clearTimeout(pending)
    current=null
    document.body.classList.remove('tracing')
    if(!Object.hasOwn(plates,key)){
      clear=setTimeout(()=>{if(!current)layer.style.cssText=''},480)
      return
    }
    const job=current={key,place}
    const start=performance.now()
    async function begin(){
      const image=new Image()
      image.crossOrigin='anonymous'
      image.decoding='async'
      image.fetchPriority='high'
      image.src='line/'+(/^\d/.test(key)?'':'through/')+key+'.webp'
      try{await image.decode()}catch{return}
      if(current!==job)return
      job.show=show
      const wait=delay-(performance.now()-start)
      if(wait>0&&document.getElementById('aircraft').dataset.stream!=='preview')
        pending=setTimeout(show,wait)
      else show()
      function show(){
        if(current!==job||!job.show)return
        job.show=null
        // Preserve the actual pixel ratio, including the taller portrait
        // margins. The long aisle has an extra quarter-sensor on each side.
        layer.style.aspectRatio=image.naturalWidth+' / '+image.naturalHeight
        layer.style.transform=key==='01-43'?'translate(-50%,-50%) scale(1.5)':''
        layer.style.maskImage='url("'+image.src+'")'
        layer.style.webkitMaskImage=layer.style.maskImage
        reposition()
        document.body.classList.add('tracing')
        parent.postMessage({app:'A380',action:'tracing'},location.origin)
      }
    }
    begin()
  }
  const route=location.hash.slice(1)
  const shot=route.match(/^(?:model\/)?(\d\d-\d\d)$/)
  const seat=route.match(/^(sit|bed)\/(\d{1,2}[A-Z])(?:\/\d\d-\d\d)?$/)
  const walk=route.match(/^walk(?:\/(\d+))?$/)
  const key=shot?.[1]||(seat?seat[1]+'-'+seat[2]:walk&&+(walk[1]||0)<=18?'walk-0':null)
  if(key)window.__a380Study(key)
}

export async function threshold(target){
  const packet=await readFile(path.join(target,'Atlas/stream/catalogue.bin'))
  const plates=studyIndex(JSON.parse(inflateSync(packet)).data)
  const code='('+install.toString()+')('+JSON.stringify(plates)+')'
  const out=await transform(code,{target:'es2022',minify:!process.env.DEBUG})
  return '<div id="study" aria-hidden="true"><div></div></div><script>'+out.code+'</script>'
}
