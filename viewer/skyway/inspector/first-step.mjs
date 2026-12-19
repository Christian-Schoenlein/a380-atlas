// The web walker can inherit the active detailed view. The offline
// inspector and the standalone cabin tour keep their own startup paths.
export function entryControls(js,patch){
  js=patch(js,"  const done=state!=='loading'",`  if(state==='ready'&&mode==='model')prepareApproach(plane,A,startWalk)
  const done=state!=='loading'`)
  js=patch(js,'function startWalk(point,frame=0){',`window.addEventListener('keyup',e=>{
  if(e.key.toLowerCase()==='w'&&plane?.eyeline?.queued)plane.eyeline.queued.held=false
})
window.addEventListener('blur',()=>{if(plane?.eyeline)plane.eyeline.queued=null})
function startWalk(point,frame=0,key,held=true){`)
  js=patch(js,'  if(point===undefined){',`  const live=point===undefined&&mode==='model'
  const bay=point===undefined&&(!focus||A.items[focus.id].group===19)&&holdFor(current)
  if(bay){
    const source=current
    if(!live||focus||bay.id!==current||!plane?.eyeline?.active||plane.clip)go(bay.id,'model')
    if(!plane?.eyeline)return
    if(bay.id!==source)plane.eyeline.returnView=source
    if(plane.initial||plane.canvas.dataset.stream!=='complete'){
      plane.eyeline.queued={key,held:!!key&&held}
      return
    }
  }
  if(live&&!bay&&waitForRoom(plane,current,A.walk,key))return
  const entry=bay?new HoldFloor(plane,bay,A,area=>{
    go(area.id,'model')
    if(area.id!=='01-63')startWalk()
  }):live&&stepFrom(plane,current,A.walk)
  if(!entry&&point===undefined){`)
  js=patch(js,"  progress('loading')\n  try{\n    if(!plane)plane=new Aircraft",`  if(!entry)progress('loading')
  try{
    if(!plane)plane=new Aircraft`)
  js=patch(js,'walker=new Walker(plane,{point,frame,source:current','walker=new Walker(plane,{entry,point,frame,source:current')
  // Keep the doorway or room that led to a walk or part inspection.
  js=patch(js,'  walker.dispose();walker=null','  if(reload&&walker.model.cargo)current=plane.eyeline.returnView||current\n  walker.dispose();walker=null')
  js=patch(js,'const shot=keep?','const shot=item.group===19&&holdFor(source)?source:keep?')
  js=patch(js,"    document.title='Cabin walk • A380'",`    if(entry&&key)takeStep(walker,key,held)
    document.title='Cabin walk • A380'`)
  js=patch(js,'w:()=>{if(!e.repeat)startWalk()}','w:()=>{if(!e.repeat)startWalk(undefined,0,e)}')
  return "import {HoldFloor,holdFor} from './skyway/inspector/freight.js'\nimport {prepareApproach} from './skyway/inspector/approach.js'\nimport {stepFrom,takeStep,waitForRoom} from './skyway/inspector/first-step.js'\n"+js
}

export function walkControls(js,patch){
  // Compare translated strings before writing the live position. Walking
  // would otherwise replace the same visible label on every rendered frame.
  js=patch(js,'const text=(id,t)=>{const a=el(id);','const text=(id,t)=>{t=inspectorText(t);const a=el(id);')
  js=patch(js,'if(b.lastElementChild.textContent!==label)b.lastElementChild.textContent=label',
    'const caption=inspectorText(label);if(b.lastElementChild.textContent!==caption)b.lastElementChild.textContent=caption')
  js=patch(js,"el('walkPlan').setAttribute('aria-valuetext',position(m))",
    "const plan=el('walkPlan'),where=inspectorText(position(m));if(plan.getAttribute('aria-valuetext')!==where)plan.setAttribute('aria-valuetext',where)")
  js=patch(js,'function position(m){',`function position(m){
  const [rx,ry]=m.pose
  if(m.room==='U1R'&&m.deck===1&&rx<11.54&&ry>.85)return 'First washroom'
  if(m.room==='M3R'&&m.deck===0&&rx>32.76&&rx<34.29&&ry>0&&ry<1.02)return 'Lavatory'`)
  js=patch(js,'constructor(plane,{seat,end,point,','constructor(plane,{seat,end,entry,point,')
  js=patch(js,'this.model=new Decks(A.walk)','this.model=entry||new Decks(A.walk)')
  // Keep the shared Walk controls (keyboard, touch, pinch and drag), but
  // leave the cabin streamer, seat map and tour on passenger decks.
  js=patch(js,'    this.listen()','    this.listen()\n    if(m.cargo)return void m.attach(this)')
  js=patch(js,'  updateLabel(){','  updateLabel(){\n    if(this.model.cargo)return')
  js=patch(js,'  sync(jump=false){','  sync(jump=false){\n    if(this.model.cargo)return this.model.sync()')
  js=patch(js,"    if(k==='escape')","    if(m.cargo&&(k===' '||k==='e'))return false\n    if(k==='escape')")
  js=patch(js,'    if(point){\n      const [x,y,z,a,p]=point\n      m.jump(Number(z>7.9),x,y,a,p)\n    }else m.seek(frame)',`    if(!entry){
      if(!point)m.seek(frame)
      else if(!restoreRoom(m,point,A.scenes['01'])){
        const [x,y,z,a,p]=point
        m.jump(Number(z>7.9),x,y,a,p)
      }
    }`)
  js=patch(js,"    plane.setShot('01-15',",`    if(entry)continueRoom(plane,this.lifetime.signal)
    else plane.setShot('01-15',`)
  js=patch(js,'    this.plane.walkTo(m.pose,jump)','    this.plane.walkTo(eyePose(m,jump),jump)')
  js=patch(js,'const changed=m.update(dt,','const changed=m.cargo?m.update(dt,forward,side,spin,this.keys.has("shift")):readyToStep(this.plane)&&advance(this.plane,stepTime(this.plane,dt),')
  return "import {inspectorText} from './skyway/lang/inspector.js'\nimport {restoreRoom,continueRoom,eyePose,advance} from './skyway/inspector/first-step.js'\n"+js
}
