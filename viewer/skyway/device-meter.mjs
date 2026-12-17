// Same files as the real site. For a test run on a device with no debugger
// attached, display local frame intervals on-screen without sending data.
import fs from 'node:fs/promises'
import path from 'node:path'
import {trace} from './pacing-trace.mjs'

const [source,dest]=process.argv.slice(2)
if(!source||!dest||!path.resolve(dest).includes('/qa/'))throw Error('Use an output under qa/')
const file=await fs.readFile(path.join(source,'index.html'),'utf8')
function measure(){
  const hud=document.createElement('span')
  hud.style='position:fixed;left:50%;top:calc(68px + env(safe-area-inset-top,0px));transform:translateX(-50%);pointer-events:none;color:white;background:#091320ce;z-index:2147483647;font:11px/1.5 ui-monospace,monospace;text-align:center;padding:5px 10px;white-space:pre;border-radius:10px'
  document.body.append(hud)
  const {body}=document,canvas=()=>document.getElementById('flight')
  let settled=0,start=0,last=0,stamp=0,view='',intro='',active=false
  const frames=[]
  let route='',running=false,lastRun='',phase='',since,first,done
  function info(){
    const a=frames.slice().sort((x,y)=>x-y)
    const p=f=>Math.round(a[Math.min(a.length-1,Math.floor(a.length*f))])
    return ((1000*frames.length/(last-start))||0).toFixed(1)+' fps   p95 '+p(.95)+'   p99 '+p(.99)+'   max '+p(1)+' ms\n'+
      Math.round(last-start)+' ms    '+a.length+' frames    '+a.filter(x=>x>50).length+' over 50 ms'
  }
  function analyse(){
    const d=window.__diagnosis
    if(!d)return ''
    const r=performance.getEntriesByType('resource')
    const summary=[]
    for(const [t,gap,elapsed,lag,,shaders,uniforms,n,buffers,draws] of d.gaps){
      if(t<start||gap<29||t>last||summary.length>9)continue
      const call=d.calls.filter(a=>a[0]>=t-gap-5&&a[0]<=t+3).sort((a,b)=>b[2]-a[2])[0]
      const active=d.activity.filter(a=>a[0]>=t-gap-5&&a[0]<=t+3).sort((a,b)=>b[1]-a[1])[0]
      const latest=r.filter(a=>a.responseEnd<t+5).sort((a,b)=>b.responseEnd-a.responseEnd)[0]
      const near=latest&&t-latest.responseEnd<350?latest.name.split('/').at(-1).split(/[?.]/)[0].slice(0,8):''
      const mark=call?call[1].slice(0,11)+' '+call[2]:active?'js '+active[1]:''
      summary.push(Math.round(t-start)+'+'+gap+'  '+draws+'/'+buffers+'/'+lag+'  '+near+' '+mark)
    }
    return summary.length?'\n'+summary.join('\n'):''
  }
  function launch(){
    const d=window.__diagnosis
    if(!d)return ''
    const r=performance.getEntriesByType('resource')
    const mark=name=>Math.round(r.find(a=>a.name.includes(name))?.responseEnd||0)
    const p=d.programs
    const programs=[p[0]?.created,p[0]?.use,p[14]?.created,p[14]?.use].map(Math.round)
    const t=d.calls.filter(a=>a[0]<settled&&a[2]>=18).slice(0,6)
    return '\nCloud / plane / program   '+[mark('world.webp'),mark('cruise.jet'),...programs].join(' ')+
      (t.length?'\n'+t.map(a=>[Math.round(a[0]),a[1].slice(0,7),a[2]].join(' ')).join('\n'):'')+analyse()
  }
  let studied,pressed=false,camera='',draws=0,stalls=0,maxIdle=0,previous=0
  function reportDraws(){
    return '\n'+draws+' updates · '+stalls+' gaps over 50 · '+Math.round(maxIdle)+' ms max'
  }
  function observe(el){
    if(!el||studied===el)return
    studied=el
    let time=0,samples=[],moves=[],origin=0
    const host=el.ownerDocument.defaultView
    const cuts=()=>host.__diagnosis
    const counter=new MutationObserver(()=>{
      if(!running)return
      const now=performance.now()
      if(previous){
        const dt=now-previous
        if(dt>50)stalls++
        maxIdle=Math.max(dt,maxIdle)
      }
      previous=now
      draws++
    })
    counter.observe(el,{attributes:true,attributeFilter:['data-draws']})
    const observer=new MutationObserver(()=>{
      if(!pressed||el.dataset.samples!=='1')return
      samples.push(performance.now())
    })
    observer.observe(el,{attributes:true,attributeFilter:['data-samples']})
    el.addEventListener('pointerdown',()=>{
      pressed=true
      camera=''
      time=performance.now()
      samples=[]
      moves=[]
      origin=host.performance.now()
    },true)
    el.addEventListener('pointermove',()=>{if(pressed)moves.push(performance.now()-time)},true)
    function reset(){
      if(pressed&&samples.length>2){
        const dt=performance.now()-time
        const fps=1000*samples.length/dt
        const gaps=samples.slice(1).map((t,i)=>t-samples[i]).sort((a,b)=>a-b)
        camera='\nDrag '+Math.round(dt)+' ms · '+samples.length+' draws · '+fps.toFixed(1)+' fps · p95 '+Math.round(gaps[Math.floor(gaps.length*.95)])+' ms'
        const report=cuts()
        const spike=gaps.at(-1)
        const over=gaps.filter(a=>a>50).length
        const lag=Math.round(samples[0]-time)
        camera+='\nFirst '+lag+' ms · max '+Math.round(spike)+' ms · '+over+' over 50 ms'
        if(report){
          const phases=Array.from({length:Math.ceil(dt/1000)},(_,i)=>i*1000)
          const line=a=>phases.map(i=>a.filter(t=>t>=i&&t<i+1000).length).join(' ')
          const shaders=report.programs.filter(p=>p.use>=origin)
          camera+='\nInputs '+line(moves)+' · Draws '+line(samples.map(t=>t-time))
          camera+='\nPrograms '+shaders.length+' / '+report.programs.length+' · '+(report.parallel?'parallel':'serial')+
            ' · '+Math.round(shaders.reduce((n,p)=>n+p.ms,0))+' ms'
          for(const row of report.programs.filter(p=>p.use>=origin||p.ms>=35&&p.state==='complete').slice(-2)){
            const [size,type,flags]=row.attributes[1]
            camera+='\n'+type.slice(0,12)+' '+size+' '+Math.round(row.ms)+' '+flags.slice(-15)
          }
          const drop=samples.slice(1).map((t,i)=>[samples[i]-time,t-samples[i]]).filter(d=>d[1]>36)
          if(drop.length)camera+='\nDrops '+drop.slice(0,4).map(([t,d])=>Math.round(t)+'+'+Math.round(d)).join('  ')
        }
      }
      pressed=false
    }
    el.addEventListener('pointerup',reset,true)
    el.addEventListener('pointercancel',reset,true)
  }
  function frame(t){
    const c=canvas(),next=body.dataset.view?.split('/')[0]
    const lens=document.querySelector('iframe')?.contentDocument
    const ready=lens?.getElementById('aircraft')?.dataset.stream
    if(ready){
      observe(lens.getElementById('aircraft'))
      const on=pressed||!!lens.querySelector(':is(#walkPlay,#legPlay,#accessPlay,#splitPlay,#rotate)[aria-pressed=true]')
      const key=location.hash.startsWith('#walk/')?'#walk':location.hash
      if(route!==key){
        camera=''
        since=t;first=done=0
        route=key
        running=false;lastRun=''
      }
      if(!first&&['preview','complete'].includes(ready))first=Math.round(t-since)||1
      if(!done&&ready==='complete')done=Math.round(t-since)||1
      phase=key+'  '+ready+'  '+(first||'…')+' / '+(done||'…')+' ms'
      if(running!==on){
        if(!on&&frames.length)lastRun=info()+reportDraws()
        if(on)draws=stalls=maxIdle=previous=0
        running=on
        frames.length=0;last=0;stamp=0;start=t
      }
    }else{
      phase='';lastRun='';running=false;route=''
    }
    if(!settled&&!body.hasAttribute('data-boot')){
      settled=Math.round(performance.now())
      if(next==='home'){start=t;frames.length=0;last=0}
    }
    if(next!==view){
      camera=''
      if(view==='tour'&&frames.length)intro=info()+analyse()
      view=next
      start=t
      frames.length=0
      stamp=last=0
      active=true
    }
    if(last&&active){
      frames.push(t-last)
      if(frames.length>18000){start+=frames.shift()}
    }
    last=t
    if(t-stamp>500){
      stamp=t
      if(phase)hud.textContent=phase+'\n'+(running?'Playing   '+(frames.length?info()+reportDraws():'Starting'):(lastRun?'Played   '+lastRun:'Ready'))+camera
      else hud.textContent=innerWidth+'×'+innerHeight+' @'+devicePixelRatio+'   '+c.width+'×'+c.height+'    open '+(settled||'…')+' ms\n'+
        view+'   '+(frames.length?info():'Starting')+(intro?'\nIntro   '+intro:view==='home'&&settled?launch():'')
    }
    requestAnimationFrame(frame)
  }
  document.addEventListener('visibilitychange',()=>{active=false;view=''})
  requestAnimationFrame(frame)
}
const page=process.env.TRACE?file.replace('<head>',
  '<head><script>('+String(trace)+')({salt:'+Number(process.env.TRACE)+'})</script>'):file
await fs.writeFile(dest,page.replace('</body>','<script>('+String(measure)+')()</script></body>'))
