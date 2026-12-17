// Validation shared by the bake and the standalone --verify pass.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { execFileSync } from 'node:child_process'
import { inflateSync } from 'node:zlib'
import { inflate, unpack } from './decode.js'

// A pair of horizontal plates gives an analytic solution for the visibility
// at height h beneath an infinite ceiling. Integrating cosine-weighted rays
// with quadratic falloff over the visible disk yields this closed form.
function blocked(h,r){
  const u=h/r
  return u>=1?0:1-4*u+3*u*u-2*u*u*Math.log(u)
}
export function checkAnalytic(tmp){
  const probe=[[0,0],[.001,0],[0,.001]], plate=[[-8,-8],[8,-8],[0,8]]
  const chunks=[]
  const u=(...a)=>chunks.push(Buffer.from(new Uint32Array(a).buffer))
  const f=(...a)=>chunks.push(Buffer.from(new Float32Array(a).buffer))
  const triangle=(pts,h,alpha=0)=>{
    for(const [x,y] of pts){f(x,y,h);u((alpha<<24)|(127<<16))}
  }
  u(6,1)
  // Probe plus self occluder. Its neighbour lies between them.
  u(0,6,6,0);triangle(probe,0);triangle(plate,.18);u(0,1,2,3,4,5)
  u(1,3,3,0);triangle(plate,.06);u(0,1,2)
  u(2,3,3,0);triangle(probe,0);u(0,1,2)
  u(3,3,0,0);triangle(plate,.01,2)
  u(4,3,3,0);triangle(probe,0);u(0,1,2)
  // Painted receiver with a 9 mm bias must still see a plate 30 mm away.
  u(5,3,3,0);triangle(probe,0,-9);u(0,1,2)
  // Rotated, mirrored, nonuniform transforms. The instance reusing mesh 1
  // is a ceiling for probe 2 only. Probe 4 faces the transparent plate.
  const bias=.00065
  u(8)
  function place(id,dx,shade=1){
    u(id,shade)
    f(.75,0,0,0, 0,0,1.2,0, 0,.5,0,0, dx,1,9,1, bias)
  }
  place(0,0);place(1,0);place(1,20,0);place(2,20);place(3,40);place(4,40);place(1,60,0);place(5,60)
  fs.writeFileSync(tmp+'/test',Buffer.concat(chunks))
  execFileSync(tmp+'/bake',[tmp+'/test',tmp+'/test-vis','512'],{stdio:'pipe'})
  const result=fs.readFileSync(tmp+'/test-vis')
  assert.equal(result.length,42)
  const own=1-blocked(.09-bias,.30)
  const nearby=1-.26*blocked(.03-bias,.30)-.74*blocked(.03-bias,1.55)
  const painted=1-.26*blocked(.021,.30)-.74*blocked(.021,1.55)
  for(const [start,r,g] of [[0,own,nearby],[3,1,1],[9,1,nearby],[12,1,1],[15,1,1],[18,1,painted]]){
    for(let i=start;i<start+3;i++){
      assert(Math.abs(result[2*i]/255-r)<.012,`local plate ${i} expected ${r}, got ${result[2*i]/255}`)
      assert(Math.abs(result[2*i+1]/255-g)<.012,`assembly plate ${i} expected ${g}, got ${result[2*i+1]/255}`)
    }
  }
  console.log('Passed analytic plate test for isolated and assembled geometry, transforms, linked instances and glass')
}

function counter(){
  return {n:0,alpha:0,r:0,g:0,exposed:0,dark:0,context:0,range:[255,0,255,0]}
}
function summarize(c){
  return {vertices:c.n,alpha:c.alpha,mean:[c.r/c.n,c.g/c.n].map(x=>+x.toFixed(2)),range:c.range,
    fullyExposed:c.exposed,belowQuarter:c.dark,darkerWhenAssembled:c.context}
}
export function verifyAtlas({web,out,scratch,meshes,groups,byFile,aoEnd,primary}){
  let bytes=0,vertices=0
  const allowed=new Set(Array.from({length:64},(_,i)=>Math.round(i*255/63)))
  const report={},total=counter(),stats=groups.map(counter)
  for(const [key,entries] of byFile){
    const src=inflate(fs.readFileSync(web+'/'+key+'.bin'))
    const packed=fs.readFileSync(out+'/'+key+'.bin')
    const data=inflate(packed)
    assert(Buffer.from(data).equals(inflateSync(packed)),key)
    bytes+=packed.length
    const level=key[2]
    let end=0,offset=0
    // Deliberately recover spans from the original manifest and decoder,
    // independently of the generator's binary working table.
    const all=meshes.filter(m=>m[level+'f']?.[0]===key).sort((a,b)=>a[level+'f'][1]-b[level+'f'][1])
    assert.equal(all.length,entries.length)
    for(const m of all){
      assert.equal(m[level+'f'][1],end)
      const parts=unpack(src,end,m[level])
      for(const [j,p] of parts.entries()){
        const [,alpha,n,,,vs,is,,shapes]=m[level][j]
        end+=vs+is+(shapes||[]).reduce((a,v)=>a+v[0],0)
        assert.equal(p.position.length,n*3)
        assert.equal(p.alpha,alpha)
        const limit=offset+n*2
        assert(limit<=data.length,key)
        for(let i=offset;i<limit;i+=2){
          const r=data[i],g=data[i+1]
          assert(allowed.has(r)&&allowed.has(g)&&r>=g,key)
          if(alpha)assert(r===255&&g===255,key)
          const c=stats[m.g]
          c.n++;c.alpha+=alpha!==0;c.r+=r;c.g+=g
          c.exposed+=g===255;c.dark+=g<64;c.context+=g<r
          c.range[0]=Math.min(c.range[0],r);c.range[1]=Math.max(c.range[1],r)
          c.range[2]=Math.min(c.range[2],g);c.range[3]=Math.max(c.range[3],g)
        }
        offset=limit
      }
    }
    assert.equal(end,src.length,key)
    assert.equal(offset,data.length,key)
    vertices+=offset/2
  }
  for(const [g,c] of stats.entries())if(c.n){
    report[groups[g]]=summarize(c)
    for(const k of Object.keys(total))if(k!=='range')total[k]+=c[k]
    for(let i=0;i<4;i++)total.range[i]=(i%2?Math.max:Math.min)(total.range[i],c.range[i])
  }
  assert.equal(vertices*2,aoEnd);assert.equal(total.n,vertices)
  assert(total.context>vertices/10&&total.exposed>0&&total.dark>0)
  const summary={blocks:byFile.size,bytes,...summarize(total)}
  fs.writeFileSync(scratch+'/summary'+(primary?'-primary':'')+'.json',JSON.stringify({...summary,groups:report},null,2)+'\n')
  console.log(summary)
}
