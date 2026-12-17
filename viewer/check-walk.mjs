import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import assert from 'node:assert/strict'
import {Decks} from './walk-engine.js'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const load=async file=>JSON.parse(await fs.readFile(path.join(root,file)))
const game=new Decks({...await load('build/walk.json'),route:await load('build/walk_path.json')})
const eyes=await load('output/Seat views.json')
assert.equal(Object.keys(eyes).length,509)
for(let i=0;i<game.grids.length;i++){
  const m=game.grids[i]
  assert.equal(m.length,game.width*game.height)
  let count=m.filter(Boolean).length
  assert(count>120000)
  const mark=new Uint8Array(m)
  const p=game.stairs[0].at(i?-1:0)
  const q=[game.address(p[0],p[1])]
  mark[q[0]]=0
  for(let j=0;j<q.length;j++){
    const id=q[j]
    for(const n of [id-1,id+1,id-game.width,id+game.width])if(mark[n]){q.push(n);mark[n]=0}
  }
  assert.equal(q.length,count)
  console.log(i,'reachable cells',count)
}
let worst=[0,''],walked=0
for(const [id,p] of Object.entries(eyes)){
  const [x,y,z]=p.eye
  game.jump(z>7.9?1:0,x,y)
  const d=Math.hypot(game.pose[0]-x,game.pose[1]-y)
  if(d>worst[0])worst=[d,id]
  assert(game.clear(game.deck,...game.pose))
  assert(d<2.1,[id,x,y,game.pose])
  game.pose[3]=y<0?Math.PI/2:-Math.PI/2
  for(let i=0;i<31;i++){
    game.update(.04,-1,0,0,true)
    if(!game.riding)assert(game.clear(game.deck,...game.pose),id)
    walked++
  }
}
for(let s of [0,1])for(let deck of [0,1]){
  const p=game.stairs[s].at(deck?-1:0)
  game.jump(deck,p[0],p[1])
  game.board(s)
  for(let i=0;i<201;i++)game.update(.032)
  assert.equal(game.deck,1-deck)
  assert(!game.riding)
  assert(game.clear(game.deck,...game.pose))
}
let n=0
for(let f=0;f<=game.last;f+=.25) {
  game.seek(f)
  assert(game.pose.every(Number.isFinite))
  if(game.flight<0)assert(game.clear(game.deck,...game.pose),[f,game.deck,game.pose])
  n++
}
console.log('Aligned',Object.keys(eyes).length,'chairs to aisles. Largest seat to map distance',worst)
console.log('Sweep',walked,'steps,',n,'tour poses,',game.last+1,'frames. Completed both stairs in both directions.')
