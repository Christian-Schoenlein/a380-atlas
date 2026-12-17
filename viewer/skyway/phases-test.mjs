import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
import {inflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import {decodePhase,restore} from './stream/phases.mjs'

const read=k=>fs.readFile(path.join('build/skyway',k+'.bin'))
const {data:{departure:{width,frames}}}=JSON.parse(inflateSync(await read('Atlas/stream/catalogue')))
const base=await read('Atlas/stream/samples')
const raw=inflateSync(base),ref=new Float32Array(raw.buffer,raw.byteOffset,raw.length/4)
const low=await read('dawn/wing-pose'),high=await read('dawn/wing-finish')
const samples=decodePhase(inflateSync(low),width,frames,false)
const error=ref.reduce((m,v,i)=>Math.max(m,Math.abs(v-samples[i])),0)
const hash=v=>createHash('sha256').update(v).digest('hex')
const initial=hash(samples)
assert(error<=1/16384)
restore(samples,decodePhase(inflateSync(high),width,frames,true))
assert(Buffer.from(samples.buffer).equals(raw))
console.log({values:samples.length,previewError:error,before:base.length,preview:low.length,combined:low.length+high.length,sha256:hash(samples)})
if(process.env.BROWSER){
  const {test,home}=await import('./qa.mjs')
  await test(async({page})=>{
    let resume
    const gate=new Promise(r=>resume=r)
    await page.route('**/dawn/wing-finish.bin',async route=>{
      await gate
      await route.fallback()
    })
    await page.goto(home+'#model/50-01')
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    for(const phase of ['preview','complete']){
      await frame.waitForFunction(phase=>window.modelQA?.plane.canvas.dataset.stream===phase,phase,{timeout:40000})
      const current=await frame.evaluate(async()=>{
        const a=modelQA.plane.departure.flight.study.samples
        const bytes=await crypto.subtle.digest('SHA-256',a)
        return Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('')
      })
      console.log(phase,current)
      resume()
      assert.equal(current,phase==='preview'?initial:hash(samples))
    }
  })
}
