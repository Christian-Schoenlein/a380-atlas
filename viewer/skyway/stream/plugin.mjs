import path from 'node:path'
import fs from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import {build} from 'esbuild'
import {rowLighting} from './row-light.mjs'
import {motionDisplay,motionTracking} from './motion-display.mjs'
import {perspective} from '../inspector/perspective.mjs'
import {walkControls} from '../inspector/first-step.mjs'
import {cabinMovement} from './cabin-movement.mjs'
import {landingLighting} from '../inspector/landing/lighting.mjs'

const here=fileURLToPath(new URL('.',import.meta.url))
const viewer=path.resolve(here,'../..')
const modulePath='./skyway/stream/runtime.js'
function patch(source,from,to){
  if(typeof from==='string'?!source.includes(from):!from.test(source))throw Error('Missing stream patch target: '+from)
  return source.replace(from,to)
}
export function adaptMain(js){
  return patch(patch(js,"if(item.thumb)img.src=item.thumb","img.loading='lazy';if(item.thumb)img.src=item.thumb"),
    "const img=el('img');img.src=picture","const img=el('img');img.loading='lazy';img.src=picture")
}
export function adaptHTML(html){
  return html.replace('<script src="Atlas/catalogue.js"></script>','')
    .replace('<script src="Atlas/photos.js"></script>','')
    .replace('<script src="Atlas/panoramas.js"></script>','')
}
function adaptDecoder(js){
  js=patch(js,"from 'meshoptimizer'","from 'meshoptimizer/meshopt_decoder.module.js'")
  js=patch(js,'MeshoptDecoder.decodeIndexBuffer(new Uint8Array(index.buffer)',"const readIndex=bytes[offset]>>>4===13?MeshoptDecoder.decodeIndexSequence:MeshoptDecoder.decodeIndexBuffer\n    readIndex(new Uint8Array(index.buffer)")
  js=patch(js,'if (Uint8Array.fromBase64)','if (source instanceof Uint8Array) return source\n  if (Uint8Array.fromBase64)')
  js=patch(js,/    const targets=\[\][\s\S]*?    return \{ position, normal, uv, finish, index, alpha, tex, targets \}/,
    "    const field=shapes?.length?readShapes(MeshoptDecoder,bytes,offset,count,shapes):null\n    if(field)offset=field.offset\n    return { position,normal,uv,finish,index,alpha,tex,field }")
  return "import {readShapes} from './skyway/stream/shapes.js'\n"+js
}
function adaptUnfold(js){
  return patch(js,/export function unfold\([^\n]*\n  const raw=unzlibSync\(bytes\.subarray\(skip\)\)/,
    'export function unfold({kind,size},raw){')
}

function adaptPlane(js){
  js=cabinMovement(js,patch)
  js="import {beginRelight,cancelRelight,cabinBeacon} from './skyway/stream/relight.js'\n"+js
  js=patch(js,'    this.activeShot=this.walk?', '    const target=this.walk?')
  js=patch(js,'    this.environment(this.activeShot.scene)\n    this.epoch++',`    beginRelight(this,target,()=>this.applyFlight(target))
  }
  applyFlight(target){
    this.activeShot=target
    this.environment(target.scene)
    this.epoch++`)
  js=patch(js,'    this.epoch=(this.epoch||0)+1','    cancelRelight(this)\n    this.epoch=(this.epoch||0)+1')
  js=patch(js,'  stop() {\n    this.finish?.cancel()', '  stop() {\n    cancelRelight(this)\n    this.finish?.cancel()')
  js=patch(js,'    const k=tex+',`    const relight=this.stage.seated&&window.LIGHT_TUNE?.relight!==false
    const k=(relight?'cabin:':'')+tex+`)
  js=patch(js,"(style?style.interior?'lamps':'moon':'day')","(relight?'cabin':style?style.interior?'lamps':'moon':'day')")
  js=patch(js,'      illuminate(shader,style)',`      if(relight)cabinBeacon(shader,style,illuminate)
      else illuminate(shader,style)`)
  js=patch(js,'      access(shader,light,features,block)',`      access(shader,light,features,block)
      if(relight)shader.fragmentShader=shader.fragmentShader.replaceAll('RE_Direct_RectArea( rectAreaLight,',
        'if(any(greaterThan(rectAreaLight.color,vec3(0.))))RE_Direct_RectArea( rectAreaLight,')`)
  // Share the Metal shader between solid artwork and cutouts without
  // introducing any additional texture lookup on unpainted geometry.
  js=patch(js,'    }\n    const passes=d.alpha===2',`      if(tex>=0&&!d.alpha&&window.LIGHT_TUNE?.palette!==false){
        shader.fragmentShader='#define USE_ALPHATEST\\n'+shader.fragmentShader
        shader.uniforms.alphaTest.value=0
      }
    }
    const passes=d.alpha===2`)
  js="import {visitCabin,floorPacket,movingCabin,walkLight,lit,waitToPaint,railPlan,newRegion,leaveRail,markRail} from './skyway/stream/stroll.js'\n"+js
  js=patch(js,'  draw() {\n    this.rotor?.update()', '  draw() {\n    if(this.walk&&waitToPaint(this))return\n    this.rotor?.update()')
  js=patch(js,'if(jump||this.lastWalk.', 'if(newRegion(this,jump)||this.lastWalk.')
  js=patch(js,'  async refresh(){','  refresh(){return visitCabin(this)}\n  async refreshPlane(){')
  js=patch(js,'const busy=this.initial||pending.size>4','const busy=this.initial||pending.size>4&&!movingCabin(this)')
  js="import {assignShapes} from './skyway/stream/shape-attributes.js'\n"+js
  js=patch(js,/      if\(d\.targets\.length\)\{[\s\S]*?d\.targets\.reduce\(\(n,t\)=>n\+t\.delta\.byteLength\+t\.normal\.byteLength,0\)/,
    '      if((mesh[level][i][8]?.length||0)!==(d.field?.layers||0))throw Error(\'Pose count mismatch\')\n      const weight=g.index.array.byteLength+assignShapes(g,d.field)')
  js=patch(js,'  load(key) {','  load(key,list) {')
  js=patch(js,'this.data=new Map()', 'this.data=new Map();this.inFlight=new Map()')
  js=patch(js,/if\(!this\.data\.has\(key\)\)\{[\s\S]*?return this\.data\.get\(key\)/,
    `if(this.data.has(key))return this.data.get(key)
    if(this.inFlight.has(key))return this.inFlight.get(key)
    const loading=(key.startsWith('seat-')?viewFile(key):horizonData(key,name=>floorPacket(this.stage,name,block))).then(bytes=>unpackAsync(bytes,0,'mesh',plans(list,A))).then(data=>{
      this.data.set(key,data.slice(0,2))
      if(this.data.size>(mobile?6:15))this.data.delete(this.data.keys().next().value)
      return data
    }).finally(()=>this.inFlight.delete(key))
    this.inFlight.set(key,loading)
    return loading`)
  js=patch(js,'id,[buffer,visible])','id,[buffer,visible,pieces])')
  js=patch(js,'const raw=unpack(buffer,','const raw=pieces?.[key]||unpack(buffer,')
  js=patch(js,'      g.computeBoundingSphere()',`      const extent=mesh[level][i][10]||d.sphere
      if(extent&&!mesh.landing)g.boundingSphere=new T.Sphere(new T.Vector3().fromArray(extent),extent[3])
      else g.computeBoundingSphere()`)
  js=patch(js,'let loaded=0,then=performance.now()','let loaded=0;const pause=budget(this)')
  js=patch(js,'if(performance.now()-then>23) {\n            await frame()\n            then=performance.now()',`const wait=pause()
          if(wait) {
            await wait`)
  js=patch(js,'    this.textures.set(name,texture)','')
  js=patch(js,"block(name).then(b=>{img.src='data:image/webp;base64,'+b}).catch(this.stage.failure)\n    return texture",
    `const atlas=artwork(this.stage,texture,imageURL(name),img,large&&!!info.small,A,id)
    this.textures.set(name,atlas)
    return atlas`)
  js=patch(js,'await Promise.all([ready,this.source.ready,this.firstFrame])',
    `const loadEpoch=this.epoch
    const sky=readyHorizon(this)
    if(this.initial)prepareView(this)
    const priority=this.initial&&Promise.all([prepareRoom(this),prepareViews(this),this.course?.plan])
    await Promise.all([ready,this.source.ready,this.firstFrame,tracks(this),sky,this.relight?.ready])
    if(priority)await Promise.race([priority,new Promise(resolve=>setTimeout(resolve,520))])
    if(loadEpoch!==this.epoch)return`)
  js=patch(js,'const state=this.selection()',`const state=this.selection()
    const walkSurveyOrigin=this.walk?this.live.position.clone():null
    const distant=widePlan(this,state,A)
    const pinned=window.LIGHT_TUNE?.horizon==='hold'
    const preview=state.preview=shouldPreview(this,state)||!!(distant&&this.initial&&!pinned)
    const fullPrints=state.selections
    if(distant&&(preview||pinned))state.selections=distant
    if(preview)roomFirst(this,state,A)
    cabinPlan(this,state,A)
    railPlan(this,state,A)
    if(this.initial&&!distant&&window.LIGHT_TUNE?.screens!==false){
      preparePrints(lib,[fullPrints],A,true)
      lightDisplays(lib,state.selections,A)
    }`)
  js=patch(js,'    for(const b of selections.values()){\n      const m=A.meshes[b.id],key=b.key',`    const inventory=distant&&selections!==distant?[...selections.values(),...distant.values()]:selections.values()
    for(const b of inventory){
      const m=A.meshes[b.id],key=b.key`)
  js=patch(js,'        const data=await lib.load(file)',`        const data=await Promise.resolve(lib.load(file,list)).catch(error=>{
          if(file.startsWith('walk-'))error.route=true
          if(file.startsWith('seat-'))error.view=true
          if(file.startsWith('view-'))error.distance=true
          throw error
        })`)
  js=patch(js,'          lib.unpackOne(key,b.level,b.id,data)',`          try{lib.unpackOne(key,b.level,b.id,data)}
          catch(error){
            if(file.startsWith('walk-'))error.route=true
            if(file.startsWith('seat-'))error.view=true
            if(file.startsWith('view-'))error.distance=true
            throw error
          }`)
  js=patch(js,'Promise.all([this.radiance.prepare(state),','Promise.all([walkLight(this,state,()=>this.radiance.prepare(state)),sharpen(this,state),')
  js=patch(js,'...Array.from({length:Math.min(3,need.length)},make)])',`...Array.from({length:Math.min(3,need.length)},make)]).catch(error=>{
      if(error.route){
        if(stamp===this.ticket&&this.enabled&&this.walk){
          leaveRail(this)
          this.ticket++
          this.refresh().catch(this.failure)
        }
        return [null]
      }
      if(error.view){
        if(stamp===this.ticket&&this.enabled&&this.eyeline&&!this.eyeline.fallback){
          this.eyeline.fallback=true
          this.ticket++
          this.refresh().catch(this.failure)
        }
        return [null]
      }
      if(!error.distance)throw error
      if(stamp===this.ticket&&this.enabled)retryWide(this)
      return [null]
    })`)
  js=patch(js,'cabin.set(cabin.current,this.radiance.meta.volumes)','walkLight(this,state,()=>movingCabin(this)?this.radiance.prepare(state):cabin.set(cabin.current,this.radiance.meta.volumes,state.preview,state.interior))')
  js=patch(js,'    const next=new T.Group()',`    const refine=distant&&!this.initial&&this.canvas.dataset.stream==='preview'&&
      window.LIGHT_TUNE?.warmSet!==false&&window.LIGHT_TUNE?.parallel!==false&&this.renderer.extensions.has('KHR_parallel_shader_compile')
    const assemble=async(selections)=>{
    const next=new T.Group()`)
  js=patch(js,'      const part=lib.parts.get(b.key)',`      if(refine){
        const wait=pause()
        if(wait)await wait
        if(stamp!==this.ticket||!this.enabled)return
      }
      const part=lib.parts.get(b.key)`)
  js=patch(js,'    plates.append(next)',`    plates.append(next)
    return {next,triangles}
    }
    const extend=preparePrints(lib,[fullPrints,distant],A)
    if(extend){
      await extend
      if(stamp!==this.ticket||!this.enabled)return
    }
    const primary=await assemble(selections)
    if(!primary||stamp!==this.ticket||!this.enabled)return
    const {next,triangles}=primary
    const group=distant&&(await assemble(distant))?.next
    if(stamp!==this.ticket||!this.enabled)return
    if(group&&this.departure)linkRig(this,group,next,A)
    if(refine){
      let ready=false
      try{
        await warmDetail(this,[next,group],pause,stamp)
        ready=stamp===this.ticket&&this.enabled
      }finally{
        if(!ready)disposeBatches(group)
      }
      if(!ready)return
    }
    if(group)mergeRigid(this,group,A)
    if(this.horizon){
      this.scene.remove(this.horizon)
      disposeBatches(this.horizon)
      this.horizon=null
    }
    this.redrawFull=this.motionShadows=false
    let moving=next.children
    if(group){
      moving=next.children.concat(group.airborne?group.children.filter(o=>!o.userData.moving):group.children)
      this.horizon=group
      this.scene.add(group)
      group.visible=false
    }`)
  for(const name of ['workshop','departure','assembly']){
    js=patch(js,'this.'+name+'?.bind(next.children)','this.'+name+'?.bind(moving)')
  }
  js=patch(js,'    this.signature=version','    this.walkSurveyOrigin=walkSurveyOrigin\n    markRail(this,state)\n    this.signature=version')
  js=patch(js,'this.radiance.aim(state)\n      this.notify',`this.walkSurveyOrigin=walkSurveyOrigin
      markRail(this,state)
      this.radiance.aim(state)
      this.eyeline?.presented(state)
      if(state.walkLight||this.canvas.dataset.stream!=='complete')lit(this,state,false,stamp)
      if(!this.walk||!waitToPaint(this))this.notify`)
  js=patch(js,'const signature=[!!this.motion','const signature=[preview,!!state.interior,!!this.motion')
  js=patch(js,'Math.min(3,need.length)','Math.min(mobile?7:12,need.length)')
  js=patch(js,'if(this.initial&&window.LIGHT_TUNE?.parallel',`if(!refine&&(this.initial||this.canvas.dataset.stream==='preview')&&window.LIGHT_TUNE?.parallel`)
  js=patch(js,'const limit=mobile?110e6:280e6','const limit=mobile?(this.stage.walk?88e6:68e6):235e6')
  js=patch(js,'    lib.trim(protect)','    lib.trim(protect)\n    trimArtwork(lib,next,preview)')
  js=patch(js,'this.initial=true',`clearTimeout(this.hold)
    if(this.canvas.dataset.stream)document.body.classList.add('refocusing')
    this.canvas.dataset.stream='loading'
    this.initial=true`)
  js=patch(js,`this.draw()
    this.notify('ready',this.revision)`,`if(this.walk&&state.walkLight)this.request()
    else if(!refine||!this.queue)this.draw()
    this.eyeline?.presented(state)
    lit(this,state,preview,stamp)
    if(!this.walk||!waitToPaint(this))this.notify('ready',this.revision)
    if(preview&&stamp===this.ticket&&this.enabled)this.refresh().catch(this.failure)`)
  js=patch(js,'      const g=new T.BufferGeometry()',`      const g=new T.BufferGeometry()
      g.userData.prism=(mesh[level][i][9]??i)+((mesh[level+'source']||level)==='h'?64:0)
      g.userData.corridor=mesh[level][i][11]
      g.userData.pretrim=level.startsWith('v')`)
  js=patch(js,'      clipSight(this,cam,this.hidden??=[])','      clipSight(this,cam,this.hidden??=[],(this.seated&&window.LIGHT_TUNE?.packAisle!==false||this.eyeline?.active&&window.LIGHT_TUNE?.packLook!==false)?(this.instances??=[]):null)')
  js=patch(js,'    this.radiance.mirrors.draw(cam)',`    this.passengerScreens?.refresh(this)
    this.radiance.mirrors.draw(cam)`)
  js=patch(js,'    const calls=this.finish?',`    let calls
    try{calls=this.finish?`)
  js=patch(js,'    const focused=this.pickInfo',`    }finally{if(this.instances?.length)restoreInstances(this.instances)}
    const focused=this.pickInfo`)
  js=patch(js,'harnessUV(this,g,id,level,d.finish.length)',"harnessUV(this,g,id,mesh[level+'source']||level,d.finish.length)")
  js=patch(js,'r.compileAsync(this.model,this.live,this.scene)','r.compileAsync(warmSet(this),this.live,this.scene)')
  js=patch(js,'      await warm\n      if(stamp!==this.ticket||!this.enabled)return',`      await warm
      if(stamp!==this.ticket||!this.enabled)return
      primeCabin(this)`)
  return `import {plans,budget} from './skyway/stream/cadence.js'\nimport {mergeRigid,linkRig,disposeBatches,warmSet,warmDetail,primeCabin} from './skyway/stream/batches.js'\nimport {horizonData,readyHorizon,widePlan,retryWide} from './skyway/stream/horizon.js'\nimport {restoreInstances} from './skyway/stream/aisle.js'\nimport {prepareView} from './skyway/stream/overlook.js'\nimport {prepareViews,cabinPlan,viewFile} from './skyway/stream/views.js'\nimport {artwork,trimArtwork,preparePrints,lightDisplays} from './skyway/stream/artwork.js'\nimport {roomFirst,prepareRoom} from './skyway/stream/first.js'\nimport {imageURL,tracks,sharpen,shouldPreview,painted} from '${modulePath}'\n`+js
}
function adaptRadiance(js){
  js="import {cabinRig,cabinImage,prepareCabin,commitRelight,warmMaps} from './skyway/stream/relight.js'\n"+js
  js=patch(js,'    this.current=data','    commitRelight(this)\n    this.current=data')
  js=patch(js,'this.lights=areaSet(p,state)',`this.lights=areaSet(p,state)
    cabinRig(stage,p,this.lights)`)
  js=patch(js,'this.skies.set(sky,panorama(sky,downsize))',`this.skies.set(sky,cabinImage(stage,sky,imageURL('sky-'+sky+(downsize?'-small':'-sky')),()=>panorama(sky,downsize)))`)
  js="import {world,response} from './skyway/stream/worlds.js'\n"+js
  js=patch(js,'probe(this.engine,sky,deckColour[floor])','world(sky,floor,()=>probe(this.engine,sky,deckColour[floor]))')
  js=patch(js,'this.film.set(film,lookup(film))','this.film.set(film,response(film,()=>lookup(film)))')
  js+="\nif(globalThis.__FLIGHT_DEBUG__)window.projectEnvironment=(engine,sky,floor)=>probe(engine,sky,deckColour[floor])\n"
  js=patch(js,'const [light,image,curve,ground]=await Promise.all([','const tasks=[')
  js=patch(js,'    ])\n    return {light,image,curve,profile,id,backdrop,ground}',`    ]
    retainLighting(this)
    if(stage.relight)tasks.push(warmMaps(stage,tasks[0],tasks[2]))
    const [light,image,curve,ground]=await Promise.all(tasks)
    return {light,image,curve,profile,id,backdrop,ground}`)
  js=`import {retainLighting,releaseTargets} from '${modulePath}'\n`+js
  js=patch(js,'if(air)data.ground(p.sun.angle)',`if(air)data.ground(p.sun.angle)
    else this.floor.userData.release()
    if(p.kind!=='backdrop')this.plinth.userData.release()`)
  js=patch(js,'sun.castShadow=cast',`sun.castShadow=cast
      if(reset)releaseTargets(stage,cast)`)
  js=patch(js,'this.cabin.set(this.cabin.key(state,id,this.meta.volumes),this.meta.volumes)',
    'prepareCabin(this,this.cabin.key(state,id,this.meta.volumes),state)')
  js=patch(js,'this.meta.aprons,this.meta.pavement)','this.meta.aprons,this.meta.pavement,state.preview,state.interior?stage.activeShot.id:null)')
  js=patch(js,'[id]||id):null),','[id]||id):null,state.preview),')
  js=patch(js,"stage.motion?.airframe?'48':id),","stage.motion?.airframe?'48':id,state.preview),")
  js=patch(js,'this.meta.panels),','this.meta.panels,state.preview),')
  js=patch(js,'this.meta.studies),','this.meta.studies,state.preview),')
  js=patch(js,'this.service.work.set(stage.pickInfo||stage.clip?null:id),','this.service.work.set(stage.pickInfo||stage.clip?null:id,state.preview),')
  js=patch(js,'stage.motion?null:id,this.meta),','stage.motion?null:id,this.meta,state.preview),')
  return js
}

function adaptCabin(js){
  js=landingLighting(js,patch)
  js=patch(js,'async function load(id,meta,small){','async function load(id,meta,small,signal){')
  js=patch(js,"block('cabin-'+id)","block('cabin-'+id,signal)")
  js=patch(js,/  set\(key,info\)\{[\s\S]*?\n  \}\n\}/,`  set(key,info,preview=false,interior=false){
    return setFields(this,key,info,preview,interior,load,readGloss,readStrips)
  }
}`)
  return "import {setFields} from './skyway/stream/volumes.js'\n"+js
}

// Keep dynamic cabin layers and all geometry CPU-side for updates, picking
// and section export. Only immutable, single-context light fields can drop
// their CPU mirror after upload. The original viewer handles context loss.
const immutable=/^(?:inspect-light|hull-gloss|casing|scatter|foils|travel-light|service-light|exhibit-light|exterior-bounce|cabin-light|cabin-gloss|flight-lamps|luminaires|pavement)\.js$/
function adaptSurface(js){
  js=patch(js,"read=async key=>unpackAsync(unbase64(await block('cabin-detail-'+key)))",
    "read=async (key,signal)=>unpackAsync(unbase64(await block('cabin-detail-'+key,signal)))")
  js=patch(js,"read(blockKey),read(key+'-'+zone)","read(blockKey,this.signal),read(key+'-'+zone,this.signal)")
  // A fixed eye cannot move onto the stairs. Allocate the precise deck
  // span and page height only, then restore both margins on Orbit / Walk.
  js=patch(js,'  set(key,info){',`  set(key,info,eye=null){
    return contactPages(this,key,info,eye)
  }
  loadPages(key,info,eye){`)
  js=patch(js,'const [planes,colours]=await','const [planes,colours]=meta.pair||await')
  js=patch(js,'if(key!==this.key){','if(key!==this.key||eye!==this.eye){\n      this.eye=eye')
  // On the level aisle the opposite deck cannot contribute. At standard
  // eye height a 69 cm pad also pulled in three unused pages upstairs.
  js=patch(js,',preload,.69)',',preload,eye ? 0 : this.stage.walk ? .64 : .69)')
  js=patch(js,'Math.max(...Object.values(records).map(v=>v.count||0))',
    'eye?Math.max(...eligible.map(i=>records[i].count)):Math.max(...Object.values(records).map(v=>v.count||0))')
  // The contact shader reaches three metres from the live camera. With
  // a survey stride of 71 cm, awaiting the next 3 m boundary before
  // requesting the following page exposes an unlit band in the aisle.
  js=patch(js,'    if(!eligible.length){',`    if(!eye&&this.stage.walk&&eligible.length<=3){
      const mid=Math.floor(x/3)+20*deck
      const upcoming=mid+(x%3<1.5?-2:2)
      if(Math.floor(upcoming/20)===deck&&records[upcoming]?.[key]&&!eligible.includes(upcoming))eligible.push(upcoming)
    }
    if(!eligible.length){`)
  js=patch(js,'atlas(eligible.length>3?6:3,','atlas(eye?eligible.length:this.stage.walk?(eligible.length>4?6:4):eligible.length>3?6:3,')
  js=patch(js,'new T.DataArrayTexture(new Uint16Array(W*rows*layers*4),W,rows,layers)','pages(W,rows,layers)')
  js=patch(js,/    const m=layout.cols,n=meta.count[\s\S]*?this.assign\(slot.index,zone\)/,
    '    return uploadPage(this,field,slot,planes,colours,lights,layout.cols,meta.count)')
  js=patch(js,/        const old=active.value.image[\s\S]*?        active.value.dispose\(\)/,
    '        enlarge(this,active.value,field)\n        active.value.dispose()')
  return "import {contactPages} from './skyway/stream/contacts.js'\nimport {pages,uploadPage,enlarge} from './skyway/stream/pages.js'\n"+js
}
function adaptExterior(js){
  js=patch(js,/function decode\(raw\)\{[\s\S]*?\n\}\n\nexport class ExteriorBounce/,'export class ExteriorBounce')
  js=patch(js,'+n*.98;','+n*(.98*exteriorBounds.w);')
  js=patch(js,'  set(key){',`  set(key,preview=false){
    preview=!!(globalThis.__A380_LIGHT_MIP__&&preview)`)
  js=patch(js,'    if(key===this.key)return this.task',`    const refine=key&&key===this.key&&this.preview&&!preview
    if(key===this.key&&!refine)return this.task
    this.preview=preview`)
  js=patch(js,'    u.exteriorBounds.value.w=0','    if(!refine){\n    u.exteriorBounds.value.w=0')
  js=patch(js,'    u.exteriorVolume.value=null','    u.exteriorVolume.value=null\n    }')
  js=patch(js,/    const task=block\('bounce-'\+key\)[\s\S]*?=decode\(raw\)/,
    `    const task=exterior(key,preview,()=>block('bounce-'+key)).then(({texture,start,bounds,range})=>{
      if(this.task!==task){texture.dispose();return}
      u.exteriorVolume.value?.dispose()`)
  return `import {exterior} from './skyway/stream/first.js'\n`+js
}

function adaptApron(js){
  js=patch(js,"async function texture(name,small,suffix='') {",`async function texture(name,small,suffix='',early=false) {
  if(early){
    try{return await sample(name,small,'dawn/apron-'+name+suffix+'.jpg')}
    catch{}
  }
  return sample(name,small,imageURL('apron-'+name+suffix))
}
async function sample(name,small,url){`)
  js=patch(js,"img.src='data:image/jpeg;base64,'+await block('apron-'+name+suffix)",'img.src=url')
  js=patch(js,'  const captures=new Map()', `  const ground=(name,small,suffix='',early=false)=>early?texture(name,small,suffix,true):
    cabinImage(stage,name,imageURL('apron-'+name+suffix),()=>texture(name,small,suffix),true,small)
  const layers=apronLayers(maps,small,ground,paving)
  group.userData.release=layers.release
  if(globalThis.__FLIGHT_DEBUG__)group.userData.trial=()=>[apronLayers(maps,small,texture,paving),maps]`)
  js=patch(js,/  group\.userData\.load=async [\s\S]*?\n  return group/,`  group.userData.load=async (...options)=>{
    if(!loading)loading=block('apron-field').then(data=>{
      for(const [k,value] of Object.entries({...airfield(group,data),rubber:null,stone:null}))maps[k]={value}
      plane=pavement(group,maps,stage.finish?.u.stratum??{value:0})
      shadows()
    })
    const [,commit]=await Promise.all([loading,layers(...options),stage.relight&&loading.then(()=>warmApron(stage,group))])
    return commit
  }
  return group`)
  return `import {apronLayers} from './skyway/stream/apron.js'\nimport {cabinImage,warmApron} from './skyway/stream/relight.js'\n`+js
}

function previewLayout(js,signature,prepare=''){
  js=patch(js,'set('+signature+'){','set('+signature+',preview=false){')
  js=patch(js,'if(key===this.key)return this.task',
    'if(key===this.key&&(!this.preview||preview))return this.task\n    this.preview=preview')
  js=patch(js,'if(!key)return this.task=Promise.resolve()',`if(!key)return this.task=Promise.resolve()
    if(preview){
      ${prepare}
      return this.task=Promise.resolve()
    }`)
  return prepare?"import {studyLayout,rotatingLayout} from './skyway/stream/variants.js'\n"+js:js
}

function adaptModule(file,js,web){
  js=rowLighting(file,js,patch)
  if(immutable.test(file)){
    js=js.replaceAll(/(\w+)\.needsUpdate=true/g,
      'if(!window.LIGHT_TUNE?.retainCPU)$1.onUpdate=t=>{t.image.data=null;t.onUpdate=null}\n    $1.needsUpdate=true')
    // Keep shader variants stable while the high-resolution fields stream in.
    // The alpha and bounds checks already skip lookups for empty grids.
    if(file==='pavement.js'){
      js=patch(js,'paving(meta,suffix){','paving(meta,suffix,subset){')
      js=patch(js,"unbase64(await block('apron-gloss'+suffix))","subset??$&")
    }
    if(file==='cabin-gloss.js'){
      // Hardware is appended below the whole cabin. Offset its depth
      // channel as well as RGB, keeping the first 38 cabin probes intact.
      js=patch(js,'const corner=(i%tiles)*172+114+Math.floor(i/tiles)*114*w',
        'const corner=(h-detail.h)*w+(i%tiles)*172+114+Math.floor(i/tiles)*114*w')
    }
    if(file==='hull-gloss.js'){
      js=patch(js,'set(key,info){','set(key,info,preview=false){')
      js=patch(js,'if(key===this.key)return this.task','if(key===this.key&&(!this.preview||preview))return this.task\n    this.preview=preview')
      js=patch(js,'if(!key)return this.task=Promise.resolve()','if(!key||preview)return this.task=Promise.resolve()')
    }
    if(file==='travel-light.js'){
      js=patch(js,'set(key,meta){','set(key,meta,preview=false){')
      js=patch(js,'u.studyGrid.value.set(...grid,n)','u.studyGrid.value.set(0,0,0,0)')
      js=patch(js,'    const task=block(\'travel-light\')','    this.active=true\n    if(preview)return\n$&')
      js=patch(js,'u.studyMap.value=texture','u.studyGrid.value.set(...grid,n)\n        u.studyMap.value=texture')
    }
    if(web&&file==='travel-light.js'){
      js="import {paletteShader} from './skyway/stream/carriage.mjs'\n"+js
      js=patch(js,/  vec4 timingSample\([\s\S]*?\n  \}\n/,'$'+'{paletteShader}\n')
      js=patch(js,'if(hit.z!=uint(travelLink))','if((hit.z&255u)!=uint(travelLink))')
      js=js.replaceAll('timingSample(index,','timingSample(hit,')
      js=patch(js,"unpackAsync(unbase64(b),0,'travel'","unpackAsync(unbase64(b),4,'carriage'")
      js=patch(js,'new T.DataTexture(data,w,rows,','new T.DataTexture(data,w,data.length/(4*w),')
    }
    if(file==='inspect-light.js'){
      // Only the static light field uses a sparse lookup. Travel has
      // its own trajectory layout and still imports dense surfaceTaps.
      js="import {lookup} from './skyway/stream/columns.mjs'\n"+js
      js=patch(js,'new T.DataTexture(pixels,w,rows,','new T.DataTexture(pixels,w,pixels.length/(4*w),')
      js=patch(js,'return {texture,casing,scatter,start:','return {texture,casing,scatter,head:Math.ceil((18+2*sources)/8)*n,start:')
      js=patch(js,'studyMap:{get value()',`studyHead:{get value(){return exhibit.detail?.head??0}},
    studyMap:{get value()`)
      js=patch(js,'const detailShader=surfaceGrid+', 'const detailShader=surfaceGrid+lookup+')
      js=patch(js,'{surfaceTaps}',"{surfaceTaps.replace('studyRow(col+','studyColumn(col+')}")
    }
    if(file==='casing.js'){
      js=patch(js,'directionalMetal(index-columns,surfaceN)','directionalMetal(index,surfaceN)')
    }
    if(file==='exterior-bounce.js')return adaptExterior(js)
    if(file==='service-light.js'){
      js=previewLayout(js,'key')
      js=patch(js,/function unpack\(bytes\)\{[\s\S]*?  const texture=new T.Data3DTexture\(rgba,w,h,d\)/,
        'function unpack([header,rgba]){\n  const [w,h,d]=header\n  const texture=new T.Data3DTexture(rgba,w,h,d)')
      js=patch(js,"unpackAsync(unbase64(encoded))","unpackAsync(unbase64(encoded),0,'service')")
    }
    if(file==='exhibit-light.js'){
      js=previewLayout(js,'key,studies',`if(window.LIGHT_TUNE?.studies!==false)this.detail=studyLayout(this.stage,key,true)
      if(key==='37')this.foil=rotatingLayout(this.stage.radiance.meta)`)
      js=patch(js,/function decode\(raw\)\{[\s\S]*?  const texture=new T.Data3DTexture\(rgba,w,h,d\)/,
        'function decode([header,rgba]){\n  const [w,h,d]=header\n  const texture=new T.Data3DTexture(rgba,w,h,d)')
      js=patch(js,"unpackAsync(unbase64(await block('exhibit-'+k)))","unpackAsync(unbase64(await block('exhibit-'+k)),0,'exhibit')")
    }
    if(file==='cabin-light.js')return adaptCabin(js)
    if(file==='luminaires.js'){
      js=patch(js,'readStrips(key,meta,stage){','readStrips(key,meta,stage,windowField){')
      js=patch(js,'const f=meta?.[part]','const f=windowField||meta?.[part]')
      js=patch(js,'const buf=await unpackAsync','const buf=windowField?.pixels||await unpackAsync')
      js=patch(js,'(id&31)*8,id>>5','(id&15)*8,id>>4')
      js=patch(js,'(id&31)*8,8+(id>>5)','(id&15)*8,16+(id>>4)')
      js=patch(js,'    const t=new T.Data3DTexture(buf','    if(!windowField)fitLamps(buf,x,y)\n    const t=new T.Data3DTexture(buf')
      js="import {fitLamps} from './skyway/stream/tiles.mjs'\n"+js
      // Quantize the nearest emitter in the original coordinate frame.
      // Re-basing in metres can flip a fixture ID at a half-cell boundary.
      js=patch(js,'uniform vec4 stripsOrigin;','uniform vec4 stripsOrigin;\n  uniform vec3 lampOffset;')
      js=patch(js,'stripsOrigin:{','lampOffset:{value:new T.Vector3()},stripsOrigin:{')
      js=patch(js,'*stripsOrigin.w;','*stripsOrigin.w-lampOffset;')
      js=patch(js,'u.stripsOrigin.value.set(...f.origin,1/f.step)',
        'u.stripsOrigin.value.set(...meta[part].origin,1/f.step)\n    u.lampOffset.value.set(...(f.offset||[0,0,0]))')
    }
    return js
  }
  switch(file){
    case 'library.js':
      js=patch(js,/import \{ inflate, unbase64 \}[\s\S]*?export const shots=/,
        `import {data as A,photos,panos,block} from '${modulePath}'\nexport {A,photos,panos,block}\nexport const shots=`)
      return patch(js,/const active=new Map\(\)[\s\S]*/,'')
    case 'walk.js':
      js=walkControls(js,patch)
      // Some Vulkan drivers replace the first drawing contexts. Construct
      // the little deck map after the GPU settles, and keep it CPU-backed.
      js=patch(js,'    plane.walk=m',`    plane.walk=m
    plane.firstFrame.then(()=>{
      if(this.lifetime.signal.aborted)return
      this.mapReady=true
      this.sync()
    },()=>{})`)
      js=patch(js,'if(this.paintDeck!==m.deck)', 'if(this.mapReady&&this.paintDeck!==m.deck)')
      js=js.replaceAll("canvas.getContext('2d')","canvas.getContext('2d',{willReadFrequently:true})")
      return "import {readyToStep,stepTime} from './skyway/stream/stroll.js'\n"+js
    case 'walk-engine.js':
      // Automatic boarding starts within 198 mm of the front threshold.
      // Carry that last stride into the existing ease instead of snapping.
      js=patch(js,'dist(this.pose,route[upper?route.length-1:0])>.15',
        'dist(this.pose,route[upper?route.length-1:0])>(index===0 ? .21 : .15)')
      return "import {fitPassage} from './skyway/inspector/landing/path.js'\n"+
        patch(js,'    this.last=this.route.positions.length-1','    fitPassage(this)\n    this.last=this.route.positions.length-1')
    case 'cabin-surface.js':return adaptSurface(js)
    case 'unfold.js':return adaptUnfold(js)
    case 'decode.js':return adaptDecoder(js)
    case 'tracking.js':return motionTracking(js,patch)
    case 'finish.js':
      js=motionDisplay(js,patch)
      js="import {warmDisplay} from './skyway/stream/display.js'\n"+patch(js,'this.scene.add(plane)','this.scene.add(plane)\n    warmDisplay(this)')
      js=patch(js,'if(this.tracking.active||updateGlass){','if(readyStill(stage,r)||this.tracking.active||updateGlass){')
      return "import {cabinPass} from './skyway/stream/aisle.js'\nimport {paintHorizon,readyStill} from './skyway/stream/horizon.js'\n"+patch(js,'      r.render(scene,camera)','      paintHorizon(stage,r,scene,camera,cabinPass)')
    case 'sight.js':
      js=patch(js,'function visible(mesh)','function visible(mesh,memo,view)')
      js=patch(js,'  for(const box of row.boxes)',`  if(memo&&(view||n>1)){
    const visible=packInstances(mesh,row.boxes,frame,memo,view)
    if(visible!==undefined)return visible
  }
  for(const box of row.boxes)`)
      js=patch(js,'function clipSight(stage,eye,hidden)','function clipSight(stage,eye,hidden,memo)')
      js=patch(js,'  for(const mesh of stage.model.children)',`  const view=memo&&walkView(stage)
  for(const mesh of stage.model.children)`)
      js=patch(js,'||visible(mesh))','||visible(mesh,memo,view))')
      js=patch(js,'const version=mesh.instanceMatrix?.version??0','const version=memo?0:mesh.instanceMatrix?.version??0')
      return "import {walkView,packInstances} from './skyway/stream/aisle.js'\n"+js
    case 'plane.js':return perspective(adaptPlane(js),patch)
    case 'motion.js':
      js=patch(js,'const a=track[lo],b=track[Math.min(lo+1,rig.steps)]','const a=lo*10,b=Math.min(lo+1,rig.steps)*10')
      js=js.replaceAll(/\.fromArray\(([ab]),([037])\)/g,'.fromArray(track,$1+$2)')
      return patch(js,'w[lo][n]*(1-r)+w[Math.min(lo+1,rig.steps)][n]*r',
        'w[lo*d.drivers.length+n]*(1-r)+w[Math.min(lo+1,rig.steps)*d.drivers.length+n]*r')
    case 'departure.js':
      return patch(patch(js,'this.flight=new FlightPath(A)','this.flight=null'),'this.flight.bind(children)','this.flight??=new FlightPath(A)\n    this.flight.bind(children)')
    case 'control-panel.js':return patch(js,'thumb.draggable=false', "thumb.loading='lazy';thumb.draggable=false")
    case 'worklight.js':
      return previewLayout(js,'id',"this.detail=studyLayout(this.stage,key,key==='02'||key==='19-doors')")
    case 'windows.js':
      js=patch(js,'if(key===this.key)return this.task','if(key===this.key&&(!this.preview||state.preview))return this.task\n    this.preview=state.preview')
      js=patch(js,'if(!key)return this.task=null','this.u.windowShape.value.w=0\n    if(!key||state.preview)return this.task=null')
      js=patch(js,'    this.u.windowShape.value.set(field.nx,field.nz,field.side,field.cols)','')
      js=patch(js,'else this.u.windowLight.value=texture','else{this.u.windowShape.value.set(field.nx,field.nz,field.side,field.cols);this.u.windowLight.value=texture}')
      js=patch(js,'if(dot(travel,sidePane','if(windowShape.w>0.&&dot(travel,sidePane')
      js="import {windowField} from './skyway/stream/artwork.js'\n"+js
      js=patch(js,/const payload=unbase64\(await block\('cabin-pane-'\+key\)\)[\s\S]*?try\{/,"const src=imageURL('cabin-pane-'+key)\n  const light=await windowField(src,f)\n  if(light)return light\n  {")
      js=patch(js,'}finally{URL.revokeObjectURL(src)}','}')
      break
    case 'immersive.js':
      js=patch(js,/const \[jpg\]=await Promise\.all\(\[block\('pano-'\+id\),this.firstFrame\]\)[\s\S]*?await image\.decode\(\)/,
        "const image=new Image()\n    image.src=imageURL('pano-'+id)\n    await Promise.all([image.decode(),this.firstFrame])")
      break
    case 'radiance.js':
      js=adaptRadiance(js)
      // fall through
    case 'apron.js':
      if(file==='apron.js'){js=adaptApron(js);break}
    case 'plinth.js':
      if(file==='plinth.js')js=patch(js,'  let current',`  let current
  group.userData.release=()=>{
    current=null
    uniforms.studio.value?.dispose()
    uniforms.studio.value=null
    floor.visible=false
    cache.clear()
  }`)
      js=patch(js,"img.src='data:image/jpeg;base64,'+await block(","img.src=imageURL(")
      break
    default:throw Error('Unknown stream module '+file)
  }
  return `import {imageURL} from '${modulePath}'\n`+js
}

const hooks=/\/(cabin-surface|inspect-light|hull-gloss|casing|scatter|foils|travel-light|service-light|exhibit-light|exterior-bounce|cabin-light|cabin-gloss|flight-lamps|luminaires|pavement|library|decode|unfold|plane|sight|tracking|finish|motion|departure|control-panel|worklight|windows|immersive|radiance|apron|plinth|walk|walk-engine)\.js$/
export function workerLayout(b){
  b.onLoad({filter:/\/decode\.js$/},async({path:p})=>({contents:adaptDecoder(await fs.readFile(p,'utf8'))}))
  b.onLoad({filter:/\/unfold\.js$/},async({path:p})=>({contents:adaptUnfold(await fs.readFile(p,'utf8'))}))
}
export function streamPlugin(){
  return {
    name:'a380-stream',
    async setup(builder){
      const config=builder.initialOptions
      if(config.write!==false||config.format!=='iife')throw Error('The streaming inspector requires write:false and format:iife')
      const bundle=async(file,extra={})=>(await build({
        entryPoints:[path.join(here,file)],platform:'browser',format:'iife',target:config.target||'es2022',
        bundle:true,write:false,minify:config.minify??true,legalComments:'none',...extra
      })).outputFiles[0].text
      const [worker,boot]=await Promise.all([
        bundle('worker.js',{plugins:[{name:'a380-pixel-layout',setup:workerLayout}]}),
        bundle('boot.js',{globalName:'streamBoot'})
      ])
      config.define={...config.define,ATLAS_DECODER:JSON.stringify(worker)}
      builder.onResolve({filter:/^\.\/transfer\.js$/},({resolveDir})=>{
        if(resolveDir===viewer)return {path:path.join(here,'transfer.js')}
      })
      builder.onLoad({filter:hooks},async({path:p})=>{
        if(path.dirname(p)!==viewer)return
        return {contents:adaptModule(path.basename(p),await fs.readFile(p,'utf8'),config.define['globalThis.__A380_LIGHT_MIP__']==='true')}
      })
      builder.onEnd(result=>{
        if(result.errors.length)return
        const files=result.outputFiles.filter(({path:p})=>p==='<stdout>'||p.endsWith('.js'))
        if(files.length!==1)throw Error('Expected one inspector bundle')
        const file=files[0]
        file.contents=new TextEncoder().encode(`(()=>{\n${boot}\nstreamBoot.run(()=>{\n${file.text}\n})\n})()\n`)
      })
    }
  }
}
