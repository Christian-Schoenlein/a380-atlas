import {readFile} from 'node:fs/promises'
import path from 'node:path'
import {inflateSync} from 'node:zlib'

// Ship the actual seats, including the gaps in partial rows, without
// fetching the model catalogue just to make or validate a pass.
export async function seatRows(target){
  const packed=await readFile(path.join(target,'Atlas/stream/catalogue.bin'))
  const {eyes}=JSON.parse(inflateSync(packed)).data
  const rows=new Map()
  for(const [id,{deck,cabin}] of Object.entries(eyes)){
    const row=Number(id.slice(0,-1))
    if(!Number.isInteger(row)||!deck||!cabin)throw Error('Missing seat data: '+id)
    const group=rows.get(row)??{deck,cabin,letters:[]}
    if(group.deck!==deck||group.cabin!==cabin)throw Error('Mixed seating in row '+row)
    group.letters.push(id.at(-1))
    rows.set(row,group)
  }
  const banks=[]
  for(const [row,{deck,cabin,letters}] of [...rows].sort(([a],[b])=>a-b)){
    const last=banks.at(-1)
    if(!last||last[0]!==deck||last[1]!==cabin)banks.push([deck,cabin,[]])
    banks.at(-1)[2].push(row+letters.sort().join(''))
  }
  return banks
}
