import {site} from './lang/site.js'
// An isolated renderer inside the shared site. It never writes to the
// outer history stack, opens a new tab or navigates the visitor away.
export async function mountInspector(host,opts){
  const frame=document.createElement('iframe')
  frame.title=site('Detailed A380 model')
  frame.allow='fullscreen'
  frame.src='model.html#'+opts.view
  const life=new AbortController()
  let started=false,resolve,reject,sequence=0,awaiting
  const ready=new Promise((yes,no)=>{resolve=yes;reject=no})
  const timer=setTimeout(()=>reject(Error('Model took too long to start')),65000)
  function dispose(){
    if(life.signal.aborted)return
    clearTimeout(timer)
    awaiting?.resolve()
    life.abort()
    frame.onload=frame.onerror=null
    frame.remove()
    reject(new DOMException('Left model','AbortError'))
  }
  opts.signal?.addEventListener('abort',dispose,{once:true,signal:life.signal})
  function send(action,value){
    if(!life.signal.aborted)frame.contentWindow?.postMessage({app:'A380',action,value},location.origin)
  }
  // A passenger screen is an overlay on this exact camera. Back should put
  // your head back on the same pillow, even if the opening is still loading.
  const displays=new Map()
  let receiver,opening=0,clean=false,reading=false
  function monitorMode(enabled){
    reading=enabled
    send('reading',enabled)
    opts.onClean?.(enabled||clean)
  }
  function dismiss(){
    ++opening
    receiver?.close()
    receiver=null
  }
  async function display(panel,push=false){
    if(!panel||receiver||life.signal.aborted||push&&history.state?.screen)return
    const request=++opening
    const state=history.state
    if(push)history.pushState({...state,depth:(state?.depth||0)+1,screen:panel},'')
    try{
      const {seatback}=await import('./inflight/index.js')
      if(request!==opening||life.signal.aborted||!history.state?.screen)return
      const saved=displays.get(panel.key)||{}
      monitorMode(true)
      receiver=seatback(panel,saved,{
        signal:life.signal,
        leave:()=>history.state?.screen?history.back():dismiss(),
        done:()=>{if(!receiver&&!life.signal.aborted)monitorMode(false)},
        paint:({image,memory})=>{
          displays.set(panel.key,memory)
          if(!panel.key.startsWith('console/'))send('monitor',{key:panel.key,image})
        }
      })
    }catch(error){
      if(life.signal.aborted||request!==opening)return
      monitorMode(false)
      if(history.state?.screen)history.back()
      opts.onError?.(error)
    }
  }
  window.addEventListener('popstate',()=>{
    if(history.state?.screen)display(history.state.screen)
    else dismiss()
  },{signal:life.signal})
  const receive=e=>{
    if(e.source!==frame.contentWindow||e.origin!==location.origin||e.data?.app!=='A380')return
    const {action,value}=e.data
    if(action==='display'){display(value,true);return}
    if(action==='clean'){
      clean=!!value
      if(reading)return
    }
    // "load" only covers model.html and its script. Wait for the catalogue
    // and hash handler before accepting a new camera or dismissing the gate.
    if(action==='ready'){
      started=true
      clearTimeout(timer)
      resolve()
      return
    }
    if(action==='shown'){
      if(awaiting?.id===value){awaiting.resolve();awaiting=null}
      return
    }
    if(action==='error'){
      if(!started)return reject(Error(value||'Model unavailable'))
      if(awaiting){awaiting.reject(Error(value||'Model unavailable'));awaiting=null;return}
    }
    const handlers={tracing:'onTracing',painted:'onPainted',view:'onView',title:'onTitle',go:'onNavigate',home:'onHome',menu:'onMenu',back:'onClose',clean:'onClean',full:'onFull',error:'onError'}
    const fn=handlers[action]
    if(fn)opts[fn]?.(value)
  }
  window.addEventListener('message',receive,{signal:life.signal})
  frame.onerror=()=>reject(Error('Model unavailable'))
  frame.onload=()=>{
    if(!frame.contentDocument?.body?.hasAttribute('data-bootstrap'))reject(Error('Model script unavailable'))
  }
  host.append(frame)
  try{await ready}
  catch(error){dispose();throw error}
  if(history.state?.screen)display(history.state.screen)
  function setView(path){
    awaiting?.resolve()
    return new Promise((resolve,reject)=>{
      awaiting={id:++sequence,resolve,reject}
      send('show',{id:sequence,path})
    })
  }
  return {setView,suspend:v=>send('suspend',v),dispose}
}
