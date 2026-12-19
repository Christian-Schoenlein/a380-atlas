import test from 'node:test'
import assert from 'node:assert/strict'
import {PerspectiveCamera,Box3,Vector3} from 'three'
import {initialState,guide,operate,adjust,advance,pages,atIdle,isStarting,
  bagTabs,airportTabs,ndModes,ndRows,dimmers,washDuration} from './systems.js'
import {controls,byID} from './layout.js'
import {cameraRig} from './camera.js'
import {sections,stations,controlName,targetId,stepText,waiting} from './labels.js'

function move(s,...ids){
  for(const id of ids){
    if(typeof id==='number')advance(s,id)
    else assert.equal(operate(s,id),null,id)
  }
  return s
}
function prepared(){
  return move(initialState(),'ext1','apu','start',7.1,'bleed','beacon','mode')
}
function running(){
  return move(prepared(),'eng1','eng2',10,'eng3','eng4',10,'mode')
}
function finish(s){
  const actions=[]
  for(let n=0;n<75;n++){
    const {index,id,view,progress}=guide(s)
    assert.ok(stations[view]&&index>=0&&index<=11&&progress>=0&&progress<=1,id)
    assert.notEqual(stepText(id)[0],id)
    assert.ok(s.engines.filter(isStarting).length<=2)
    if(id==='running')return actions
    if(waiting(id)){advance(s,1.7);continue}
    const target=targetId(id)
    assert.equal(byID.get(target).view,view)
    if(id.startsWith('idle'))adjust(s,target,0,true)
    else move(s,target)
    actions.push(id)
    advance(s,.27)
  }
  assert.fail('Guide could not recover '+JSON.stringify(s))
}

test('the eleven gestures take the aircraft from cold to four idling engines',()=>{
  const s=initialState()
  assert.equal(s.power,false)
  assert.deepEqual(finish(s),['ext1','apu','start','bleed','beacon','mode','eng1','eng2','eng3','eng4','normal'])
  assert.ok(s.engines.every(atIdle))
  assert.ok(s.engines.every(e=>e.n1>20&&e.n1<22&&e.n3>64&&e.egt>380&&e.ff>500))
  assert.ok(s.fuel<104280)
})
test('one continuous clock drives boot, ignition, light-off and temperature peak',()=>{
  const s=move(initialState(),'ext1',1.2)
  assert.ok(Math.abs(s.boot-.5)<1e-6)
  move(s,'apu','start',3)
  assert.equal(s.boot,1)
  assert.ok(s.apu.rpm>25&&s.apu.rpm<49)
  assert.equal(operate(s,'bleed'),'apuWait')
  move(s,4.1,'bleed','mode','eng1',2)
  const e=s.engines[0]
  assert.equal(e.phase,'crank')
  assert.equal(e.ff,0)
  assert.ok(e.n3>0&&e.egt===16)
  advance(s,3.3)
  assert.equal(e.phase,'light')
  assert.ok(e.egt>570&&e.ff>0)
  advance(s,4)
  assert.ok(atIdle(e)&&e.egt<428)
})
test('disallowed starts leave the master off and never queue a future start',()=>{
  const s=initialState()
  assert.equal(operate(s,'eng3'),'ext1')
  move(s,'ext1','apu','start',8,'bleed')
  assert.equal(operate(s,'eng3'),'mode')
  move(s,'mode','eng1','eng2')
  assert.equal(operate(s,'eng3'),'spooling')
  advance(s,10)
  assert.ok(!s.engines[2].master)
  move(s,'park')
  assert.equal(operate(s,'eng3'),'park')
  move(s,'park','main3')
  assert.equal(operate(s,'eng3'),'main3')
  move(s,'main3')
  adjust(s,'thrust3',.5,true)
  assert.equal(operate(s,'eng3'),'idle3')
  assert.ok(!s.engines[2].master)
  finish(s)
})
test('power transfer, APU interruption and restart',()=>{
  const s=move(initialState(),'ext1','apu','start',5,'apuBat',.12)
  assert.equal(guide(s).id,'apuBat')
  move(s,'apuBat')
  assert.equal(operate(s,'start'),'coast')
  advance(s,6)
  move(s,'start',7.2,'ext1')
  assert.ok(s.power&&!s.external)
  move(s,'apuGen1','apuGen2')
  assert.equal(s.power,false)
  move(s,'ext1','bleed','mode','eng1',4,'bleed',.2)
  assert.equal(s.engines[0].phase,'stop')
  assert.equal(s.engines[0].ff,0)
  finish(s)
  move(s,'ext1','apu')
  assert.equal(s.power,true)
  move(s,'gen1','gen2','gen3','gen4')
  assert.equal(s.power,false)
  move(s,'gen4')
  assert.equal(s.power,true)
  assert.equal(s.boot,0)
})
test('individual and linked throttle, fuel cut-off and coast down',()=>{
  const s=running()
  adjust(s,'thrust2',1,true)
  assert.ok(s.engines[1].n1<22)
  advance(s,8)
  assert.ok(s.engines[1].n1>90&&s.engines[0].n1<22)
  adjust(s,'thrust',.63,true)
  advance(s,10)
  assert.ok(s.engines.every(e=>e.n1>64&&e.n1<66))
  move(s,'main2')
  assert.equal(s.engines[1].phase,'stop')
  advance(s,1)
  assert.ok(s.engines[1].n1<40&&s.engines[1].n1>10)
  assert.equal(guide(s).id,'mode')
  advance(s,12)
  assert.equal(s.engines[1].n1,0)
  assert.ok(s.engines[0].n1>60)
  finish(s)
})
test('numerical limits, heading wrap and every SD page',()=>{
  const s=running()
  adjust(s,'hdg',361,true);assert.equal(s.hdg,1)
  adjust(s,'hdg',-2);assert.equal(s.hdg,359)
  adjust(s,'vs',-15000,true);assert.equal(s.vs,-6000)
  adjust(s,'alt',99);assert.equal(s.alt,14900)
  adjust(s,'alt',NaN);assert.equal(s.alt,14900)
  adjust(s,'range',6,true);assert.equal(s.range,640)
  move(s,'range');assert.equal(s.range,10)
  const sequence=[]
  for(let i=0;i<pages.length;i++){sequence.push(s.page);move(s,'nextPage')}
  assert.deepEqual(sequence,pages)
})
test('independent lamp banks, momentary washer and dimmer travel',()=>{
  const s=initialState()
  for(const id of ['lampTest','washer'])assert.equal(operate(s,id),'ext1')
  move(s,'ext1','landingR','lampTest','washer',.22)
  assert.ok(s.landingR&&!s.landing&&s.washer&&s.lampTest)
  move(s,.18,'landing','landingR')
  assert.ok(!s.washer&&s.wash>0&&s.landing&&!s.landingR)
  move(s,'washer')
  assert.equal(s.wash,washDuration)
  move(s,washDuration+.05)
  assert.equal(s.wash,0)
  move(s,'washer','ext1')
  assert.ok(!s.wash&&!s.washer&&!s.lampTest)
  for(const [id,[lo,hi]] of Object.entries(dimmers)){
    adjust(s,id,-1,true);assert.equal(s[id],lo)
    if(id==='domeLevel')assert.ok(!s.dome)
    adjust(s,id,2,true);assert.equal(s[id],hi)
    move(s,id);assert.equal(s[id],lo)
  }
  move(s,'dome')
  assert.equal(s.domeLevel,1)
  for(let n=0;n<3;n++){move(s,'wiper');assert.equal(s.wiper,(n+1)%3)}
})
test('screen tabs and panel controls share one selection',()=>{
  const s=initialState()
  for(const id of ['bag:FLIGHT','map:RWY','nd:WX'])assert.equal(operate(s,id),'ext1')
  move(s,'ext1')
  for(const [index,name] of bagTabs.entries()){
    move(s,'bag:'+name)
    assert.equal(s.bagPage,index)
    move(s,'bagPage')
    assert.equal(s.bagPage,(index+1)%bagTabs.length)
  }
  for(const name of airportTabs){
    move(s,'map:'+name)
    assert.equal(s.airport,name==='EXIT'?'MAP':name)
  }
  for(const [index] of ndModes.entries()){
    adjust(s,'ndMode',index,true)
    move(s,'ndMode')
    assert.equal(s.ndMode,(index+1)%ndModes.length)
  }
  for(const key of ndRows[0]){
    move(s,'nd:'+key)
    assert.deepEqual(ndRows[0].filter(name=>s.layers[name]),[key])
  }
  move(s,'nd:ARPT','nd:TERR','nd:TRAF','nd:WX')
  assert.ok(s.layers.WX&&!s.layers.TERR&&s.layers.TRAF&&!s.layers.ARPT)
  move(s,'nd:WX','nd:VV')
  assert.ok(!s.layers.WX&&!s.layers.TERR&&!s.layers.VV)
  assert.deepEqual(initialState().layers,running().layers)
})
test('radio line keys, correction, entry and transfer stay local to each session',()=>{
  const s=initialState()
  assert.equal(operate(s,'radio:5'),'ext1')
  move(s,'ext1','radio:select2','radio:1','radio:9','radio:erase')
  for(const n of '22750')move(s,'radio:'+n)
  assert.equal(s.radio.standby[1],'122.750')
  move(s,'radio:swap2')
  assert.equal(s.radio.active[1],'122.750')
  assert.equal(s.radio.standby[1],'132.375')
  assert.equal(initialState().radio.active[1],'132.375')
})
test('all controls have a named station, finite placement and action labels',()=>{
  const all=sections.flatMap(([,choices])=>choices)
  assert.equal(all.length,new Set(all).size)
  for(const c of controls){
    assert.ok(all.includes(c.view)&&stations[c.view],c.id)
    assert.ok(c.at.toArray().every(Number.isFinite),c.id)
    assert.ok(controlName(c.id))
  }
})
test('observer transitions go around both seat backs and headrests',()=>{
  // Extents of parts 660–662, mirrored for the first officer.
  const head=new Box3(new Vector3(3.407,.457,6.935),new Vector3(3.600,.835,7.242))
  const seat=new Box3(new Vector3(3.298,.411,6.313),new Vector3(3.663,.881,6.967))
  for(const [width,height] of [[1536,960],[390,740],[667,320]]){
    const live=new PerspectiveCamera(65,width/height,.006,180)
    const rig=cameraRig({width,height,live,orbit:{target:new Vector3()}},false)
    for(const [name,detail] of [['captain'],['ois'],['pilots'],['captain','right']]){
      for(const to of [name,'deck']){
        rig.move(to,to===name&&detail)
        for(let i=0;i<180&&rig.moving;i++){
          rig.animate(1/120)
          const eye=live.position.clone()
          eye.y=Math.abs(eye.y)
          assert.ok(Math.min(head.distanceToPoint(eye),seat.distanceToPoint(eye))>.085,name+' '+eye.toArray())
        }
        assert.ok(!rig.moving)
      }
    }
    rig.dispose()
  }
})
test('guide can always resume after a detour in free play',()=>{
  let seed=381
  const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/2**32}
  for(let i=0;i<250;i++){
    const s=[initialState,prepared,running][i%3]()
    for(let n=0;n<38;n++){
      const c=controls[Math.floor(rand()*controls.length)]
      if(c.kind==='thrust')adjust(s,c.id,rand(),true)
      else operate(s,c.id)
      advance(s,rand()*1.7)
    }
    finish(s)
    assert.ok(s.engines.every(atIdle))
  }
})
