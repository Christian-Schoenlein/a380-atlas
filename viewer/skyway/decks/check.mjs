import { chromium, webkit } from 'playwright'
import { build } from 'esbuild'
import { readFile,writeFile } from 'node:fs/promises'
import { gpuFlags,device } from '../../qa-gpu.mjs'
import { fileURLToPath } from 'node:url'
const root=fileURLToPath(new URL('../../../',import.meta.url))
const output=root+'qa/skyway/decks/'
const src=root+'build/skyway/decks/'
const table=JSON.parse(await readFile(root+'build/web/manifest.json','utf8')).assembly
const assembly=Object.fromEntries(table.groups.map(a=>[a.code,a]))
const {outputFiles}=await build({stdin:{contents:`
import * as T from 'three'
import { loadDecks } from './index.js'
const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true})
document.body.appendChild(renderer.domElement)
renderer.domElement.id='metal'
const s=new T.Scene()
s.background=new T.Color(0xb7d2ec)
window.ready=(async()=>{
    const begin=performance.now()
    const {groups,update,dispose}=await loadDecks({base:location.origin+'/'})
    console.log("loaded in",performance.now()-begin)
    const assembly=${JSON.stringify(assembly)}
    const expected=Object.keys(assembly).filter(key=>!/^(skin|keel|wing|cap|tail|rad|aerial|fin|exh|pylon|engine|cowl)/.test(key))
    if(expected.length!==34||Object.keys(groups).length!==34)throw Error('Wrong assembly count')
    let triangles=0,bytes=0
    for(const key of expected){
        const g=groups[key]
        if(!g?.children.length)throw Error('Missing group '+key)
        s.add(g)
        for(const mesh of g.children){
            const geo=mesh.geometry
            const n=geo.attributes.position.count
            if(!geo.attributes.position.array.every(Number.isFinite)||!geo.index.array.every(i=>i<n))throw Error('Broken stream '+key)
            triangles+=(geo.index.count-geo.userData.low)/3*(mesh.count||1)
            for(const a of [geo.index,...Object.values(geo.attributes)])bytes+=a.array.byteLength
        }
    }
    console.log('verified',expected.length,'groups',triangles,'full faces',bytes,'attribute bytes')
    window.finish=async()=>{
        for(const side of [1,-1]){
            update({side,cut:-1,spread:0,openness:1})
            for(const half of ['L','R']){
                for(const prefix of ['body','trim']){
                    const hidden=(half==='L'?-1:1)===side
                    if(groups[prefix+half].children[0].visible===hidden)throw Error('Incorrect side cut')
                }
            }
            update({side,cut:-1,spread:1,openness:0})
            for(const g of Object.values(groups)){
                if(g.children.some(m=>!m.visible))throw Error('Missing exploded component')
            }
        }
        dispose()
        const {textures,geometries}=renderer.info.memory
        if(textures||geometries)throw Error('Buffers retained after disposal')
        const ctl=new AbortController()
        const cancelled=loadDecks({base:location.origin+'/',signal:ctl.signal})
        ctl.abort()
        try{
            await cancelled
            throw Error('Expected abort')
        }catch(e){if(e.name!=='AbortError')throw e}
        console.log('validated restoration, cleanup and cancellation')
    }
    const gl=renderer.getContext()
    const sample=new Uint8Array(4)
    function sync(){gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,sample)}
    window.bench=(config)=>{
        window.shot(config)
        const [w,h,p,look,fov]=config
        const camera=new T.PerspectiveCamera(fov,w/h,.05,400)
        camera.up.set(0,0,1)
        const costs=[]
        const N=32
        for(let i=0;i<N;i++){
            camera.position.set(p[0]+i*.023,p[1],p[2])
            camera.lookAt(...look)
            const a=performance.now()
            renderer.render(s,camera)
            sync()
            if(i>=4)costs.push(performance.now()-a)
        }
        costs.sort((a,b)=>a-b)
        return {p50:costs[14],p95:costs[26],...renderer.info.render}
    }
    window.shot=([w,h,p,look,fov=24,side=-1,spread=0,cut=-1,only])=>{
        renderer.setSize(w,h)
        const camera=new T.PerspectiveCamera(fov,w/h,.05,400)
        camera.up.set(0,0,1)
        camera.position.set(...p)
        camera.lookAt(...look)
        update({side,cut,openness:1-spread,spread})
        for(const [k,g] of Object.entries(groups)){
            g.position.fromArray(assembly[k].delta).multiplyScalar(spread)
            g.visible=only?k===only:!!spread||!['wtL','wtR','btL','btR','nose'].includes(k)
        }
        renderer.render(s,camera)
        console.log('info',renderer.info.render.calls,renderer.info.render.triangles)
        return renderer.domElement.toDataURL()
    }
})()
`,resolveDir:root+'viewer/skyway/decks'},write:false,bundle:true})
const safari=!!process.env.WEBKIT
const b=await (safari?webkit:chromium).launch({args:safari?[]:gpuFlags})
try{
const page=await b.newPage()
const errors=[]
page.on('console',msg=>{console.log(msg.text());if(msg.type()==='error')errors.push(msg.text())})
page.on('pageerror',err=>{console.log(err);errors.push(err)})
await page.route('**/*',async r=>{
    const f=new URL(r.request().url()).pathname
    if(f==='/')return r.fulfill({contentType:'text/html',body:'<!DOCTYPE html><body><script src="/app.js"></script>'})
    if(f==='/app.js')return r.fulfill({contentType:'text/javascript',body:outputFiles[0].text})
    if(['/decks.bin','/deck.webp','/light.webp','/decks-worker.js'].includes(f))return r.fulfill({path:src+f.slice(1)})
    return r.fulfill({status:204})
})
await page.goto('http://fixture.localhost/')
await page.evaluate(()=>window.ready)
await device(page,'metal')
for(const [id,config] of Object.entries({
    port:[1700,360,[31,-76,11],[31,0,6.6],10],
    star:[1500,330,[31,76,11],[31,0,6.6],10,1],
    angle:[1600,540,[-15,-54,19],[27,0,6],18],
    rows:[1220,820,[18,-14,8.35],[24,0,7.36],19],
    bins:[1200,820,[32,14,9.7],[26,0,7.36],19,1],
    nose:[1120,700,[-2,-16,9],[7,0,6.6],23],
    twist:[1120,760,[62,-14,8],[54,0,7],20],
    split:[1400,920,[-23,-73,34],[28,0,5.6],40,-1,1],
    body:[1100,660,[8,-15,6.8],[14,0,6.6],26,-1,0,75,'bodyL'],
    trim:[1100,660,[8,-15,6.8],[14,0,6.6],26,-1,0,75,'trimL'],
    phone:[780,1688,[14,-22,8.2],[21,0,6.6],50],
    flight:[1040,650,[7,-7,8],[3.3,0,6.76],19,-1,0,-1,'flight'],
    av:[1040,650,[-3,-7,5.6],[3.3,0,4],24,-1,0,-1,'av'],
    partial:[1260,420,[-11,-69,17],[30,0,5.8],18,-1,0,18],
    galley:[1060,730,[20.3,-13,7.86],[20.3,0,7.3],18],
    hold:[1060,730,[11,-13,6.1],[12,0,3.8],18],
    rear:[1060,730,[46,-13,6.1],[46,0,7.3],18],
    upper:[1200,820,[31,-17,13],[25,0,8.7],16,-1,0,-1,'upper'],
    chairs:[1100,650,[29,-11,7.5],[25,0,6.2],14]
})){
    if(process.argv.length>2&&!process.argv.slice(2).includes(id))continue
    const png=await page.evaluate(conf=>window.shot(conf),config)
    if(process.env.BENCH)console.log(id,await page.evaluate(conf=>window.bench(conf),config))
    await writeFile(output+(safari?'webkit-':'')+id+'.png',Buffer.from(png.split(',')[1],'base64'))
}
await page.evaluate(()=>window.finish())
if(errors.length)throw Error('WebGL verification failed')
}finally{await b.close()}
