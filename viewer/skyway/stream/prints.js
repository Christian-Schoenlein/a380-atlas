import {RepeatWrapping} from 'three'

// Some of the 4K atlases cover both decks. A camera may only need the
// printed numerals on one oven or the placard in a washroom. Use the
// bounds of the active primitives, including objects behind the camera.
export function planPrints(lib,lists,data,owned,boundsOnly=false){
  const covers=new Map()
  const enabled=window.LIGHT_TUNE?.printBounds!==false&&!lib.stage.walk
  for(const set of lists){
    if(!set)continue
    for(const b of set.values()){
      if(!b.high)continue
      for(const row of data.meshes[b.id][b.level]){
        const id=row[0]
        if(id<0||!data.textures[id]?.small)continue
        const s=row[7]
        let box=covers.get(id)
        if(!box)covers.set(id,box=[1,1,0,0])
        box[0]=Math.min(box[0],s[6])
        box[1]=Math.min(box[1],s[7])
        box[2]=Math.max(box[2],s[6]+65535*s[8])
        box[3]=Math.max(box[3],s[7]+65535*s[9])
        if(!enabled)box[0]=box[1]=-1
      }
    }
  }
  lib.printBounds=covers
  if(boundsOnly)return
  const jobs=[]
  for(const [id,bounds] of covers){
    const map=lib.textures.get('art-'+id)
    const update=owned.get(map)?.fit?.(bounds,lib.stage.initial)
    if(update)jobs.push(update)
  }
  return jobs.length?Promise.all(jobs):null
}

function windowOf(start,end,length,max,wrap){
  const pad=128
  const first=(Math.floor(start*length/pad)-1)*pad
  const last=(Math.ceil(end*length/pad)+1)*pad
  const l=wrap?first:Math.max(0,first),r=wrap?last:Math.min(max,last)
  if(r-l>max*.84||start<0||end>1||r<=l)return [0,max]
  return [l,r-l]
}

export function printExtent(texture,width,height,limit,box){
  const rows=Math.min(height,Math.ceil(height*limit/128)*128)
  const base=[0,0,width,rows,width,rows]
  if(!box||box[0]<0||box[1]<0||box[2]>1||box[3]>1||width*rows<1.6e6)return base
  const [x,w]=windowOf(box[0],box[2],width,width,texture.wrapS===RepeatWrapping)
  const [y,h]=windowOf(box[1],box[3],height,rows,texture.wrapT===RepeatWrapping)
  return [x,y,w,h,width,rows]
}

export function containsPrint(previous,current){
  if(!previous)return false
  const [x,y,w,h]=current
  return previous[0]<=x&&previous[1]<=y&&previous[0]+previous[2]>=x+w&&previous[1]+previous[3]>=y+h
}
