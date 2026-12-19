// Standalone visual checks. If OUT is set, also save lossless review sheets.
import {chromium,webkit} from 'playwright'
import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const {OUT,WEBKIT}=process.env
const compiled=await build({bundle:true,format:'iife',write:false,globalName:'glass',
  stdin:{contents:"export * from './displays.js';export * from './systems.js'",
    resolveDir:fileURLToPath(new URL('.',import.meta.url))}})
const browser=await (WEBKIT?webkit:chromium).launch({headless:true})
try{
  const page=await browser.newPage({viewport:{width:1546,height:1978}})
  await page.addScriptTag({content:compiled.outputFiles[0].text})
  const {count,checks,errors,snapshots}=await page.evaluate(save=>{
    const {initialState,operate,adjust,advance,renderDisplay,pages,ranges,ndModes,bagTabs,airportTabs}=glass
    const s=initialState(),errors=[],snapshots=[]
    const dims={RMP:[320,158],ISIS:[160,160],DDR:[160,160],BRAKE:[160,160],EFB:[444,300],CLOCK:[224,84]}
    const solid=document.createElement('canvas'),g=solid.getContext('2d',{alpha:false,willReadFrequently:true})
    const sheet=document.createElement('canvas'),sheetCtx=sheet.getContext('2d')
    let count=0,checks=0,cols=0,cw=0,ch=0
    function newSheet(n,m,width=384,height=492){
      cw=width+4
      ch=height+4
      sheet.width=n*cw
      sheet.height=m*ch
      sheetCtx.fillStyle='#37404f'
      sheetCtx.fillRect(0,0,sheet.width,sheet.height)
      cols=n
    }
    function finish(id){
      if(save)snapshots.push([id,sheet.toDataURL('image/png').split(',')[1]])
    }
    const original=g.fillText
    g.fillText=function(text,x,y,...rest){
      if(/NaN|undefined|Infinity|^0-/.test(text))errors.push(String(text))
      return original.call(g,text,x,y,...rest)
    }
    function paint(kind,i,scale=1,x=2,y=2,state=s){
      const [w,h]=dims[kind]||[384,492]
      solid.width=w*scale
      solid.height=h*scale
      renderDisplay(g,kind,state)
      const mx=g.getTransform()
      if(!mx.isIdentity)errors.push('Leaked transform on '+kind)
      const pixels=g.getImageData(0,0,solid.width,solid.height).data
      let hash=0
      for(let j=0;j<pixels.length;j+=4){
        hash=Math.imul(hash^pixels[j]^pixels[j+1]<<8^pixels[j+2]<<16,16777619)
      }
      if(!state.power&&pixels.some((v,i)=>v!==pixels[i%4]))errors.push('Power off '+kind)
      if(i!=null)sheetCtx.drawImage(solid,i%cols*cw+x,Math.floor(i/cols)*ch+y,
        kind==='CLOCK'?355:solid.width,kind==='CLOCK'?80:solid.height)
      count++
      return hash
    }
    const kinds=['EWD','PFD','ND','OANS','SD','FPLN','INIT','EFB','RMP','ISIS','DDR','BRAKE','CLOCK']
    newSheet(4,2)
    const off=paint('EWD')
    operate(s,'ext1')
    advance(s,1.3)
    const boot=paint('EWD',0)
    advance(s,1.2)
    const idle=paint('EWD',1)
    if(new Set([off,boot,idle]).size!==3)errors.push('Power and self test')
    operate(s,'apu')
    operate(s,'start')
    advance(s,3.8)
    const runningUp=paint('SD',2)
    advance(s,3.4)
    if(runningUp===paint('SD',3))errors.push('APU did not start')
    for(const id of ['bleed','beacon','belts','nav','mode','eng1','eng2'])operate(s,id)
    advance(s,1.6)
    const cranking=paint('EWD',4)
    advance(s,8)
    operate(s,'eng3')
    advance(s,3.7)
    operate(s,'eng4')
    advance(s,1.7)
    const firing=paint('EWD',5)
    paint('SD',6)
    advance(s,9)
    operate(s,'mode')
    const running=paint('EWD',7)
    if(new Set([idle,cranking,firing,running]).size!==4)errors.push('Engine transitions')
    finish('start')
    newSheet(4,2)
    adjust(s,'thrust',.61,true)
    adjust(s,'hdg',20)
    adjust(s,'flaps',2)
    advance(s,3)
    for(const [i,kind] of kinds.slice(0,7).entries())paint(kind,i)
    paint('EFB',7,.85)
    paint('RMP',7,1,2,262)
    finish('flight')
    newSheet(1,1,847,160)
    for(const [j,kind] of ['ISIS','DDR','BRAKE','CLOCK'].entries())paint(kind,0,1,2+j*164)
    finish('standby')
    newSheet(4,3)
    const sd=new Set()
    for(const [i,key] of pages.entries()){
      operate(s,'sd:'+key)
      sd.add(paint('SD',i))
    }
    if(sd.size!==pages.length)errors.push('Duplicate system page')
    const partial=structuredClone(s)
    for(const id of ['gen1','ext2','bat4','apuGen1'])operate(partial,id)
    paint('SD',11,1,2,2,partial)
    finish('system')
    // Both sides of a comparison use the same time and system page. A clock
    // tick or automatic page selection must not mask a stale instrument.
    function reacts(target,ids,dial=false){
      for(const id of ids.split(' ')){
        const a=structuredClone(s),b=structuredClone(s)
        if(dial)adjust(b,id,1)
        else operate(b,id)
        if(id.startsWith('thrust')){
          advance(a,.45)
          advance(b,.45)
        }
        const subpage=pages.includes(target)
        if(subpage)a.page=b.page=target
        const draw=state=>paint(subpage?'SD':target,null,1,2,2,state)
        if(draw(a)===draw(b))errors.push(target+' ignores '+id)
        checks++
      }
    }
    reacts('APU','apu apuGen1 apuGen2 bleed')
    reacts('BLEED','bleed pack1 pack2 air1 air2 air3 air4')
    reacts('COND','pack1 pack2')
    reacts('ELEC','gen1 gen2 gen3 gen4 ext1 ext2 ext3 ext4 bat1 bat2 bat3 bat4 apuGen1 apuGen2 apuBat')
    reacts('FUEL','main1 main2 main3 main4')
    reacts('WHEEL','park')
    reacts('BRAKE','park')
    reacts('EWD','mode autoThrust park beacon belts nav taxi landing landingR strobe eng1 eng2 eng3 eng4')
    reacts('EWD','thrust1 thrust2 thrust3 thrust4',true)
    reacts('ENG','thrust1 thrust2 thrust3 thrust4',true)
    reacts('PFD','fd autoThrust nd:LS')
    reacts('PFD','hdg alt spd vs qnh flaps',true)
    reacts('ND','hdg alt range ndMode',true)
    reacts('ND','nd:CSTR nd:WPT nd:VORD nd:NDB nd:ARPT nd:VOR1 nd:VOR2 nd:WX nd:TERR nd:TRAF nd:VV')
    reacts('ISIS','qnh',true)
    reacts('EFB','qnh flaps',true)
    reacts('F/CTL','flaps spoilers',true)
    const clock=paint('CLOCK')
    advance(s,1)
    if(clock===paint('CLOCK'))errors.push('Clock not ticking')
    newSheet(4,2)
    const modes=new Set()
    const nav=structuredClone(s)
    for(let i=0;i<ndModes.length;i++){
      adjust(nav,'ndMode',i,true)
      modes.add(paint('ND',i,1,2,2,nav))
    }
    if(modes.size!==ndModes.length)errors.push('Duplicate compass mode')
    adjust(nav,'ndMode',3,true)
    operate(nav,'nd:WX')
    operate(nav,'nd:TRAF')
    paint('ND',5,1,2,2,nav)
    operate(nav,'nd:TERR')
    operate(nav,'nd:CSTR')
    paint('ND',6,1,2,2,nav)
    operate(nav,'nd:LS')
    paint('PFD',7,1,2,2,nav)
    finish('navigation')
    newSheet(3,2,444,300)
    const tabs=new Set()
    for(const [j,key] of bagTabs.entries()){
      operate(nav,'bag:'+key)
      tabs.add(paint('EFB',j,1,2,2,nav))
    }
    if(tabs.size!==bagTabs.length)errors.push('Duplicate flight bag page')
    finish('bag')
    newSheet(3,2)
    tabs.clear()
    for(const [j,key] of airportTabs.entries()){
      operate(nav,'map:'+key)
      tabs.add(paint('OANS',j,1,2,2,nav))
    }
    if(tabs.size!==airportTabs.length-1)errors.push('Airport views, Exit should restore the map')
    finish('airport')
    newSheet(4,2)
    const charts=new Set()
    for(let i=0;i<ranges.length;i++){
      adjust(s,'range',i,true)
      charts.add(paint('ND',i))
    }
    if(charts.size!==ranges.length)errors.push('Duplicate range')
    adjust(s,'qnh',1002,true)
    paint('ISIS')
    adjust(s,'qnh',950,true)
    adjust(s,'alt',43000,true)
    adjust(s,'hdg',0,true)
    adjust(s,'vs',-6000,true)
    adjust(s,'flaps',4,true)
    paint('PFD',7)
    finish('range')
    const before=JSON.stringify(s)
    for(const scale of [.5,1.5]){
      if(new Set(kinds.map(kind=>paint(kind,null,scale))).size!==kinds.length)errors.push('Duplicate display')
    }
    if(JSON.stringify(s)!==before)errors.push('Renderer changed the simulator')
    const dark=initialState()
    for(const kind of kinds)paint(kind,null,1,2,2,dark)
    return {count,checks,errors,snapshots}
  },!!OUT)
  assert.deepEqual(errors,[])
  if(OUT){
    await fs.mkdir(OUT,{recursive:true})
    for(const [name,b64] of snapshots)await fs.writeFile(path.join(OUT,name+'.png'),Buffer.from(b64,'base64'))
  }
  console.log(WEBKIT?'WebKit':'Chromium',count,'display renders,',checks,'switch / dial responses')
}finally{await browser.close()}
