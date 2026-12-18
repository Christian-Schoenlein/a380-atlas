// Run from the repository root with FOLDER=build/flight7.
import assert from 'node:assert/strict'
import {inflateSync} from 'node:zlib'
import {readFile} from 'node:fs/promises'
import path from 'node:path'
import {seatRows} from './roster.mjs'
import {passengerName,passLink,readPass,roster} from './link.js'

const folder=process.env.FOLDER||'build/flight7'
globalThis.__A380_ROWS__=await seatRows(folder)
globalThis.location=new URL('https://example.org/flights/atlas/?lang=de&extra=omit#pass')
const {eyes}=JSON.parse(inflateSync(await readFile(path.join(folder,'Atlas/stream/catalogue.bin')))).data
const seats=roster()
assert.equal(seats.size,509)
assert.deepEqual([...seats.keys()].sort(),Object.keys(eyes).sort())
let links=0
for(const [id,seat] of seats){
  assert.equal(seat.number+seat.letter,id)
  assert.equal(seat.cabin,eyes[id].cabin)
  assert.equal(seat.deck,eyes[id].deck)
  for(const name of ['Alex Morgan','Zoë / 山田 ✈','نور علي','🎟️','あ'.repeat(48)]){
    for(const style of ['sunset','blueprint']){
      const pass={name,seat:id,style}
      const url=new URL(passLink(pass))
      assert.equal(url.origin+url.pathname,location.origin+location.pathname)
      assert.equal(url.search,'')
      assert.deepEqual(readPass(url.hash),pass)
      links++
    }
  }
}
assert.equal(passengerName(' \t Zoe\u0308  \u202e \nHuber\u0000 '),'Zoë Huber')
assert.equal(passengerName(' \u200b\u2066 \u2069'),'')
assert.equal(passengerName('x'.repeat(49)),'')
for(const route of ['#pass','#seat/71A','#sit/71A','#model/25-01'])assert.equal(readPass(route),null)
for(const route of ['','75A/QQ/sunset','01A/QQ/sunset','71A/QQ/unknown','71A/QQ/sunset/extra',
  '71A/_w/blueprint','1A/5/sunset','1A/IA/sunset','1A/%/sunset','1A/'+Buffer.from('x'.repeat(49)).toString('base64url')+'/sunset',
  '71A/'+'z'.repeat(300)+'/sunset','1A//blueprint']){
  assert.deepEqual(readPass('#board/'+route),{invalid:true})
}
console.log(seats.size,'seats checked against the catalogue,',links,'round trips and malformed links passed.')
