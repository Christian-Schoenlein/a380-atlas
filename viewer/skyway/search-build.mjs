import fs from 'node:fs/promises'
import path from 'node:path'
import {inflateSync,deflateSync} from 'node:zlib'
import {directory} from './destinations.js'

// Use the inspector's real catalogue rules when generating the quick finder,
// including the alternate gear, engine and bed states.
export async function makeFinder(repo,site){
  const file=path.resolve(repo,'build/skyway/stream/Atlas/stream/catalogue.bin')
  const bundle=JSON.parse(inflateSync(await fs.readFile(file)))
  const library=await fs.readFile(path.join(repo,'viewer/library.js'),'utf8')
  const get=library.slice(library.indexOf('export const shots='),library.indexOf('const active=new Map()')).replaceAll('export ','')
  const {shots,partIDs,seats,tidy}=new Function('A','photos','panos',get+'\nreturn {shots,partIDs,seats,tidy}')(bundle.data,bundle.photos,bundle.panos)
  const views=Object.values(shots).map(({id,label,chapter,name})=>['model/'+id,label,chapter.label,id,label!==name?name:''])
  const parts=partIDs.filter(i=>!bundle.data.items[i].props?.seat_id).map(i=>{
    const item=bundle.data.items[i]
    if(item.props?.restFor)return ['bed/'+item.props.restFor,item.title,item.subtitle,'46-01','sleep bed']
    return ['part/'+i,item.title,item.subtitle,'',tidy(item.path.slice(1).join(' '))]
  })
  const seatRows=[...seats].map(([n,i])=>['sit/'+n,'Seat '+n,bundle.data.items[i].subtitle,'','seat '+n])
  for(const [label,go,k] of Object.values(directory).flat()){
    if(go.startsWith('model/')&&!shots[go.split('/')[1]])throw Error('Missing 3D camera '+go)
    if(go.startsWith('pano/')&&!bundle.panos.includes(go.split('/')[1]))throw Error('Missing 360 '+go)
    if(go.startsWith('bed/')&&!bundle.data.beds.eyes[go.split('/')[1]])throw Error('Missing bed '+go)
    if(/^\d\d-\d\d$/.test(k))await fs.access(path.join(repo,'build/skyway/cinema/thumb',k+'.webp'))
  }
  if(seats.size!==509||views.length!==485||partIDs.length!==5649)throw Error('Incomplete finder')
  const bytes=deflateSync(JSON.stringify([...views,...seatRows,...parts]),{level:9})
  await fs.writeFile(path.join(site,'find.bin'),bytes)
}
