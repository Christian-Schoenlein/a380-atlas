import { MeshoptDecoder } from 'meshoptimizer/meshopt_decoder.module.js'
import { unzlibSync } from 'fflate'

async function unpack(base){
    const res=await fetch(base+'decks.bin')
    if(!res.ok)throw Error('Missing deck model '+res.status)
    const bytes=typeof DecompressionStream==='function' && res.body
        ? await new Response(res.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()
        : unzlibSync(new Uint8Array(await res.arrayBuffer())).buffer
    const n=new DataView(bytes).getUint32(0,true)
    const records=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,4,n)))
    let off=n+4
    function decode([count,len,vs,is,box,skip,poses,coarse=0]){
        const d=new Uint8Array(count*16)
        MeshoptDecoder.decodeVertexBuffer(d,count,16,new Uint8Array(bytes,off,vs))
        const ids=new Uint16Array(len)
        MeshoptDecoder.decodeIndexBuffer(new Uint8Array(ids.buffer),len,2,new Uint8Array(bytes,off+vs,is))
        off+=vs+is
        return {count,ids,box,skip,poses,d,coarse}
    }
    return {records,decode}
}

function geometry(parts){
    let n=0,k=0,low=0
    for(const {count,ids,poses,coarse} of parts){
        n+=count*(1+poses.length)
        k+=ids.length*(1+poses.length)
        low+=coarse*(1+poses.length)
    }
    const p=new Float32Array(3*n), norm=new Int8Array(3*n), uv=new Float32Array(2*n), finish=new Uint8Array(4*n), mask=new Uint8Array(n)
    const index=n>65535 ? new Uint32Array(k) : new Uint16Array(k)
    let offset=low,base=0,start=0
    for(const {count,ids,box,skip,poses,d,coarse} of parts){
        const u=new Uint16Array(d.buffer)
        for(let i=0;i<count;i++){
            const j=i+base
            for(let a=0;a<3;a++){
                p[j*3+a]=box[a]+box[a+3]*u[i*8+a]
                norm[j*3+a]=2*d[i*16+8+a]
            }
            uv[j*2]=u[8*i+6]/4096
            uv[j*2+1]=u[8*i+7]/4096
            finish[4*j]=Math.min(255,d[i*16+6]*16)
            finish[4*j+1]=Math.min(255,(d[i*16+7]&63)*16)
            mask[j]=d[i*16+7]>>6
            finish[4*j+2]=(d[i*16+11]&15)*17
            finish[4*j+3]=(d[i*16+11]>>4)*17
        }
        const original=base
        for(let t=-1;t<poses.length;t++){
            if(t>=0){
                const m=poses[t]
                for(let i=0;i<count;i++){
                    let a=(original+i)*3,b=(base+i)*3
                    for(let j=0;j<3;j++){
                        p[b+j]=p[a]*m[j]+p[a+1]*m[4+j]+p[a+2]*m[8+j]+m[12+j]
                        norm[b+j]=Math.round(norm[a]*m[j]+norm[a+1]*m[4+j]+norm[a+2]*m[8+j])
                    }
                }
                if((skip>>t)&1)mask.fill(0,base,base+count)
                else mask.copyWithin(base,original,original+count)
                uv.copyWithin(base*2,original*2,(original+count)*2)
                finish.copyWithin(base*4,original*4,(original+count)*4)
            }
            for(let i=0;i<coarse;i++)index[start++]=ids[i]+base
            for(let i=coarse;i<ids.length;i++)index[offset++]=ids[i]+base
            base+=count
        }
    }
    // Bounds stay in the same aircraft frame as the mesh. Compute them here
    // so the first frame does not walk hundreds of thousands of vertices.
    const min=[Infinity,Infinity,Infinity], max=[-Infinity,-Infinity,-Infinity]
    for(let i=0;i<p.length;i+=3){
        for(let j=0;j<3;j++){
            min[j]=Math.min(min[j],p[i+j])
            max[j]=Math.max(max[j],p[i+j])
        }
    }
    return {p,index,norm,uv,mask,finish,low,min,max}
}

async function decodeAll(base){
    const [{records,decode}]=await Promise.all([unpack(base),MeshoptDecoder.ready])
    const parts=[],transfer=[]
    function put(key,batch,poses){
        const g=geometry(batch)
        for(const a of [g.p,g.index,g.norm,g.uv,g.mask,g.finish])transfer.push(a.buffer)
        parts.push({key,poses,...g})
    }
    for(const [key,items] of Object.entries(records)){
        const batch=[],seats=[]
        for(const item of items){
            const part=decode(item)
            if(!part.skip&&part.poses.length>=6&&part.count>220){
                put(key,[{...part,poses:[]}],part.poses)
            }else (part.coarse?seats:batch).push(part)
        }
        if(batch.length)put(key,batch)
        if(seats.length)put(key,seats)
    }
    postMessage({parts},transfer)
}
self.onmessage=({data})=>decodeAll(data).catch(e=>postMessage({error:String(e)}))
