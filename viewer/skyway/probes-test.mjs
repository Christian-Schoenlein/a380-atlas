// Check the complete light volume and the duplicate apron texels used
// during trilinear filtering against the original dense probe bake.
import {readFile} from 'node:fs/promises'
import {inflateSync} from 'node:zlib'
import {expand} from './flight/field.js'
import assert from 'node:assert/strict'
const [dense,sparse='build/skyway/air/return.bin']=process.argv.slice(2)
const load=async file=>new Uint8Array(inflateSync(await readFile(file)))
const a=await load(dense),b=await load(sparse)
const [w,h,d,side]=new Uint32Array(a.buffer,16,4)
const offset=32+(side+2)**2*7*4*2
assert.deepEqual(a.subarray(0,offset),b.subarray(0,offset))
const source=new Uint32Array(a.buffer,offset)
const t=expand(b,offset,w,h,d)
const {codes,nx,ny,nz}=t
const length=w*h*d
assert.equal(source.length,length*3)
let checks=0
for(let k=0;k<nz;k++)for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
  const at=4*((k*ny+j)*nx+i)
  const z0=3*k,y0=3*j,x0=3*i
  for(let z=0;z<4&&z0+z<d;z++)for(let y=0;y<4&&y0+y<h;y++)for(let x=0;x<4&&x0+x<w;x++){
    const address=codes[at]+x+(codes[at+1]+y)*64+(codes[at+2]+z)*4096
    const base=x0+x+w*(y0+y+h*(z0+z))
    if(t.a[address]!==source[base]||t.b[address]!==source[base+length]||t.e[address]!==source[base+length*2])
      throw Error('Mismatch at '+base+' in tile '+at/4)
    checks++
  }
}
console.log({voxels:length,bytesBefore:length*12,bytesAfter:3*t.a.byteLength+codes.length,checked:checks})
