// Compare the analytically filtered wing markings with the actual
// projection of the high-detail meshes in the installed panel packet.
import assert from 'node:assert/strict'
import {inflateSync} from 'node:zlib'
import {readFile} from 'node:fs/promises'
import {upperCover} from './upper-cover.js'

const file=await readFile((process.env.FOLDER||'build/flight7')+'/air/panels.bin')
const block=inflateSync(file.subarray(256))
const rails=new Uint16Array(block.buffer,block.byteOffset,512*5)
const n=(block.length-5120)/3
const skin=new Uint8Array(4096*640)
let pos=-1
for(let i=0;i<n;i++){
  pos+=block.readUInt16LE(5120+i*2)
  if(pos>=skin.length)break
  skin[pos]=block[5120+n*2+i]
}
const table=new Float32Array(1882*12)
upperCover(table,rails)
const caps=new Set(),seams=new Set()
for(let i=0;i<512;i++){
  const p=(1226+i)*12
  for(let k=0;k<5;k++)assert.equal(table[p+k],rails[i*5+k]/1024)
  const [x,y,radius,start,bend]=table.slice(p+5,p+10)
  const s=4.4+i*32.96/511
  if(Math.abs(y-s)<.13){
    const u=Math.floor((y-2.)/38.5*3072)
    const v=Math.floor((x-17.35-.722*y)/(20.65-.36*y)*640)
    let count=0
    for(let b=-3;b<=3;b++)for(let a=-3;a<=3;a++){
      if(skin[(v+b)*4096+u+a]>55)count++
    }
    assert.ok(count>=36,'No cap under the flange at '+y)
    assert.ok(Math.abs(radius-(y<20?.108:.083))<.00001)
    caps.add(y)
  }
  if(Math.abs(start-s)<.085){
    const col=Math.floor((start+bend*.5-2.)/38.5*3072)
    let hits=0
    for(let v=0;v<640;v++){
      const m=v*4096+col
      if(Math.max(skin[m-1],skin[m],skin[m+1])>5)hits++
    }
    assert.ok(hits>120,'No joint along the fasteners at '+start)
    seams.add(start)
  }
}
// The final outboard seam is beyond the end of the corrosion field.
assert.equal(caps.size,10)
assert.equal(seams.size,17)
console.log(caps.size,'covers and',seams.size,'joints aligned on both sides')
