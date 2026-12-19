import {unpackAsync} from './transfer.js'
// Sparse irradiance on the opaque side of an actual triangle, at a finer
// scale than the free-space grid. No UV atlas, triangle ID or lens required.
// A fragment from a different LOD may use a sample only if its tangent
// plane agrees. At silhouettes the continuous, directional field takes over.
import * as T from 'three'
import {block} from './library.js'
import {unbase64} from './decode.js'

const options=window.LIGHT_TUNE||{}
const W=1024
const read=async key=>unpackAsync(unbase64(await block('cabin-detail-'+key)))

export const contactDecl=`
  uniform highp usampler2DArray nearSurface;
  uniform ivec3 nearSlots,nearAbove,nearCell;
  uniform vec3 nearBands;
  uniform vec4 nearParameters;
  uvec4 nearRead(int page,int addr){
    return texelFetch(nearSurface,ivec3(addr&1023,addr>>10,page),0);
  }
  void addFixture(inout vec4 best,uint packedLight,float weight){
    uint code=packedLight>>8u;
    if(code==0u)return;
    float id=float(packedLight&255u);
    float power=(exp2(float(code)*(17./255.))-1.)*(weight/4096.);
    if(best.x==id)best.y+=power;
    else if(best.z==id)best.w+=power;
    else if(best.y<best.w&&power>best.y)best.xy=vec2(id,power);
    else if(power>best.w)best.zw=vec2(id,power);
  }
  vec4 nearIrradiance(vec3 point,vec3 face,vec3 roomLight,float area,out vec4 lamps,out int page){
    lamps=vec4(0.);page=-1;
    float reach=1.-smoothstep(2.16,2.995,abs(cameraPosition.x-point.x));
    if(nearParameters.w==0.||reach<=.001||abs(point.y)>3.56||point.x<0.||point.x>=60.)return vec4(0.);
    int floorId=point.z>=7.8?2:(point.z>=5.?1:0);
    reach*=nearBands[floorId];
    if(reach<=.001)return vec4(0.);
    int segment=int(point.x/3.);
    int id=segment+floorId*20;
    page=(id==nearSlots.x?0:(id==nearSlots.y?1:(id==nearSlots.z?2:-1)));
    if(page<0)page=id==nearAbove.x?3:(id==nearAbove.y?4:(id==nearAbove.z?5:-1));
    if(page<0)return vec4(0.);
    float pitch=nearParameters.x;
    float zbase=floorId==2?7.8:(floorId==1?5.:2.15);
    vec3 pos=point-vec3(float(segment)*3.-pitch,-3.6,zbase-pitch);
    vec3 plane=pos,n=face;
    vec3 a=abs(n);
    ivec3 sz=nearCell;
    int column=sz.y*sz.z+sz.z*sz.x;
    if(a.x>max(a.y,a.z)){
      plane=pos.yzx;n=face.yzx;sz=nearCell.yzx;
      column=0;
    }else if(a.y>a.z){
      plane=pos.zxy;n=face.zxy;sz=nearCell.zxy;
      column=nearCell.y*nearCell.z;
    }
    vec2 grid=plane.xy/pitch-.5;
    ivec2 ij=ivec2(floor(grid));
    if(any(lessThan(ij,ivec2(0)))||any(greaterThanEqual(ij,sz.xy-1)))return vec4(0.);
    vec2 t=fract(grid);
    int start=column+ij.y*sz.x+ij.x;
    // The sample lattice can extend just under an adjoining panel.
    // Its last row is then in deep shadow, even on a bright wall. Keep
    // both estimates until we know whether this footprint also contains
    // a well-lit, coplanar neighbour. A shadow shared by the four taps
    // (e.g. the underside of an open bin) must stay dark.
    const vec3 luma=vec3(.2126,.7152,.0722);
    float scale=1./max(.00001,dot(roomLight,luma));
    float support=0.;
    vec4 weighted=vec4(0.),visible=vec4(0.);
    for(int k=0;k<4;k++){
      ivec2 stepIJ=ivec2(k&1,k>>1);
      vec2 off=(vec2(stepIJ)-t)*pitch;
      vec2 mixUV=1.-abs(vec2(stepIJ)-t);
      float fraction=mixUV.x*mixUV.y;
      if(fraction<.0005)continue;
      int address=start+stepIJ.x+stepIJ.y*sz.x;
      uvec4 head=nearRead(page,address);
      int count=int(n.z<0.?head.z:head.w);
      if(count==0)continue;
      int left=int(head.x+(head.y<<16u))+(n.z<0.?0:int(head.z));
      int right=left+count;
      float target=(plane.z-dot(n.xy,off)/n.z)*8192.;
      // Search the current column only. Nearest depth is measured at
      // the tangent-plane projection, not at the current pixel.
      int lo=left,hi=right;
      for(int j=0;j<8;j++){
        if(lo>=hi)break;
        int mid=(lo+hi)>>1;
        if(float(nearRead(page,mid).x)<target)lo=mid+1;
        else hi=mid;
      }
      int addressHit=min(lo,right-1);
      uvec4 hit=nearRead(page,addressHit);
      if(lo>left&&lo<right){
        uvec4 back=nearRead(page,lo-1);
        if(target-float(back.x)<float(hit.x)-target){hit=back;addressHit=lo-1;}
      }
      vec2 xy=(vec2(hit.y&255u,hit.y>>8u)-128.)/147.;
      vec3 normalHit=vec3(xy,sign(n.z)*sqrt(max(0.,1.-dot(xy,xy))));
      vec3 delta=vec3(off,float(hit.x)/8192.-plane.z);
      float error=abs(dot(normalHit,delta));
      float agree=smoothstep(.70,.963,dot(normalHit,n));
      float weight=agree*(1.-smoothstep(.078*pitch,.47*pitch,error));
      weight*=float(hit.w>>8u)/31.;
      if(weight<=.001)continue;
      vec3 code=vec3(hit.z&255u,hit.z>>8u,hit.w&255u);
      vec3 e=(exp2(code*(14./255.))-1.)/2048.;
      int m=nearCell.x*nearCell.y*2+nearCell.x*nearCell.z;
      int item=addressHit-m;
      uvec4 pair=nearRead(page,int(nearParameters.y)+(item>>1));
      uvec2 lights=(item&1)==0?pair.xy:pair.zw;
      addFixture(lamps,lights.x,fraction*weight);
      addFixture(lamps,lights.y,fraction*weight);
      float w=fraction*weight;
      float relative=dot(e,luma)*scale;
      support=max(support,min(1.,10.*w)*relative);
      vec4 contribution=vec4(e,1.)*w;
      weighted+=contribution;
      visible+=contribution*smoothstep(.067,.275,relative);
    }
    lamps.yw*=nearParameters.w*reach*min(1.38,1./max(.001,weighted.a));
    weighted=mix(weighted,visible,smoothstep(.22,.45,support));
    return vec4(weighted.rgb/max(.0001,weighted.a),smoothstep(.02,area,weighted.a)*nearParameters.w*reach);
  }
`

function atlas(layers,rows){
  const field=new T.DataArrayTexture(new Uint16Array(W*rows*layers*4),W,rows,layers)
  field.format=T.RGBAIntegerFormat
  field.type=T.UnsignedShortType
  field.internalFormat='RGBA16UI'
  field.minFilter=field.magFilter=T.NearestFilter
  field.needsUpdate=true
  return field
}
const empty=atlas(1,1)

// At a landing, both decks are in sight. Carry illumination on each side
// of the slab. The extra range grows continuously towards a stair aperture.
// The preload margin covers a walking update even at the brisk walking rate.
const fade=T.MathUtils.smoothstep
function bands({x,y,z},out,pad=0){
  const front=Math.max(6.5-x,x-11.12,Math.abs(y)-.80)
  const aft=Math.max(55.06-x,x-57.5,Math.abs(y)-1.73)
  const hatch=Math.max(18.37-x,x-19.51,Math.abs(y)-.51)
  const lower=1.-fade(Math.abs(5.-z),.035+pad,.43+pad+1.04*(1.-fade(hatch-pad,0.,1.32)))
  const upper=1.-fade(Math.abs(7.8-z),.035+pad,.43+pad+1.73*(1.-fade(Math.min(front,aft)-pad,0.,1.32)))
  if(z<5)return out.set(1,lower,0)
  if(z<7.8)return out.set(lower,1,upper)
  return out.set(0,upper,1)
}
const preload=new T.Vector3()

export class SurfaceLight{
  constructor(stage){
    this.stage=stage
    this.key=null
    this.slots=[]
    this.u={nearSurface:{value:empty},nearSlots:{value:new T.Vector3(-1,-1,-1)},
        nearAbove:{value:new T.Vector3(-1,-1,-1)},nearBands:{value:new T.Vector3(1,1,1)},
        nearCell:{value:new T.Vector3(1,1,1)},nearParameters:{value:new T.Vector4()}}
  }
  focus(eye){
    if(this.key)bands(eye,this.u.nearBands.value)
  }
  assign(i,id){
    const slots=i<3?this.u.nearSlots:this.u.nearAbove
    slots.value.setComponent(i%3,id)
  }
  async fill(slot,zone,meta,layout,key,bank,field,lights){
    const blockKey=bank+'-'+zone
    const [planes,colours]=await Promise.all([read(blockKey),read(key+'-'+zone)])
    if(field!==this.u.nearSurface.value||slot!==this.slots[slot.index])return
    const m=layout.cols,n=meta.count
    const stride=field.image.height*W
    if(2*m+5*n!==planes.length||colours.length!==7*n||m+n+Math.ceil(n/2)>stride)throw new Error('Surface light block size')
    const data=field.image.data
    let at=stride*4*slot.index,sum=m
    for(let i=0;i<m;i++){
      const a=planes[i],b=planes[m+i]
      data[at++]=sum&65535;data[at++]=sum>>16
      data[at++]=a;data[at++]=b;sum+=a+b
    }
    if(sum!==m+n)throw new Error('Surface light column count')
    for(let i=0,j=m*2;i<n;i++,j++){
      data[at++]=planes[j]+(planes[j+n]<<8)
      data[at++]=planes[j+n*2]+(planes[j+n*3]<<8)
      data[at++]=colours[i]+(colours[i+n]<<8)
      data[at++]=colours[i+n*2]+(planes[j+n*4]<<8)
    }
    at=4*(stride*slot.index+this.u.nearParameters.value.y)
    for(let i=0;i<n;i++){
      data[at++]=colours[i+n*3]+(colours[i+n*4]<<8)
      data[at++]=colours[i+n*5]+(colours[i+n*6]<<8)
    }
    const header=4*(stride*slot.index+this.u.nearParameters.value.z)
    data.set(lights,header)
    field.addLayerUpdate(slot.index)
    field.needsUpdate=true
    this.assign(slot.index,zone)
  }
  set(key,info){
    if(options.near===false||this.stage.motion?.airframe)key=null
    const bank=key==='19'?'portal':(key==='46'||key==='47'||key?.startsWith('bed'))?'bed':'upright'
    const records=info?.[bank]
    const {x,y,z}=this.stage.live.position
    if(!records||Math.abs(y)>(key==='19'?6.6:4.4)||z<2.1||z>10.9||x<.5||x>59)key=null
    const active=this.u.nearSurface
    if(key!==this.key){
      if(active.value!==empty){
        active.value.dispose()
        active.value=empty
      }
      this.slots=[]
      this.key=key
      this.u.nearSlots.value.set(-1,-1,-1)
      this.u.nearAbove.value.set(-1,-1,-1)
      this.u.nearParameters.value.w=0
    }
    if(!key)return Promise.resolve()
    const weights=bands(this.stage.live.position,preload,.69)
    const deck=z>=7.8?2:z>=5?1:0
    const opposite=deck===1?(z<6.4?0:2):1
    const eligible=[]
    for(const level of [deck,opposite]){
      if(weights.getComponent(level)<=0)continue
      const mid=Math.floor(x/3)+20*level
      for(const k of [mid,mid-1,mid+1])
        if(Math.floor(k/20)===level&&records[k]?.[key])eligible.push(k)
    }
    if(!eligible.length){
      this.u.nearParameters.value.w=0
      return Promise.resolve()
    }
    const meta=records.geometry
    if(active.value===empty||active.value.image.depth<eligible.length){
      const count=Math.max(...Object.values(records).map(v=>v.count||0))
      const half=meta.cols+count
      const end=half+Math.ceil(count/2)
      this.u.nearParameters.value.y=half
      this.u.nearParameters.value.z=end
      const field=atlas(eligible.length>3?6:3,Math.ceil((end+1024)/W))
      if(active.value!==empty){
        // Keep completed uploads when expanding. Any outstanding promise
        // belongs to the old texture, so give its slot to the new request.
        const old=active.value.image
        const stride=4*old.width*old.height
        for(const slot of this.slots){
          if(!slot)continue
          const i=slot.index,at=i*stride
          if(this.u.nearSlots.value.getComponent(i)!==slot.id){this.slots[i]=null;continue}
          field.image.data.set(old.data.subarray(at,at+stride),at)
          field.addLayerUpdate(i)
        }
        active.value.dispose()
      }
      active.value=field
      this.u.nearCell.value.set(...meta.sz)
      this.u.nearParameters.value.x=1/meta.rate
    }
    this.u.nearParameters.value.w=options.near??1
    for(let i=0;i<this.slots.length;i++)if(this.slots[i]&&!eligible.includes(this.slots[i].id)){
      this.slots[i]=null
      this.assign(i,-1)
    }
    const jobs=eligible.map(id=>{
      let slot=this.slots.find(a=>a?.id===id)
      if(!slot){
        const index=[0,1,2,3,4,5].find(i=>!this.slots[i])
        slot=this.slots[index]={index,id}
        slot.promise=this.fill(slot,id,records[id],meta,key,bank,active.value,records.lights[key]).catch(err=>{
          if(slot===this.slots[index])this.slots[index]=null
          throw err
        })
      }
      return slot.promise
    })
    return Promise.all(jobs)
  }
}

// Integrate a visible fixture against the anisotropic footprint of the
// moving eye. Area and disk lights keep their real shape and position.
// Each term is normalized to the measured diffuse solid angle, so a
// partially obscured lamp cannot brighten metal through a seat or shelf.
export const fixtureDecl=`
  uniform float cabinFixtures;
  #if NUM_RECT_AREA_LIGHTS == 0
    uniform highp sampler2D ltcCabinA,ltcCabinB;
  #else
    #define ltcCabinA ltc_1
    #define ltcCabinB ltc_2
  #endif
  vec3 oneFixture(int layer,vec2 light,vec3 p,vec3 n,vec3 eye,mat3 lobe){
    if(light.x<.5||light.y<.00012)return vec3(0.);
    int index=int(nearParameters.z)+4*(int(light.x)-1);
    vec4 center=vec4(nearRead(layer,index));
    vec4 h=vec4(nearRead(layer,index+1));
    vec3 width=(h.xyz-32768.)/8192.;
    vec3 height=(vec3(nearRead(layer,index+2).xyz)-32768.)/8192.;
    vec4 spec=vec4(nearRead(layer,index+3));
    vec3 source=center.xyz/1024.-vec3(0.,5.,0.);
    if(center.w>1.5){
      vec3 z=normalize(source-p);
      float radius=max(h.w/8192.,.012)*.886227;
      width=normalize(cross(z,abs(z.x)<.8?vec3(1.,0.,0.):vec3(0.,1.,0.)))*radius;
      height=cross(z,width);
    }
    vec3 rectangle[4];
    rectangle[0]=source+width-height;
    rectangle[1]=source-width-height;
    rectangle[2]=source-width+height;
    rectangle[3]=source+width+height;
    float lambert=LTC_Evaluate(n,eye,p,mat3(1.),rectangle).x;
    if(lambert<.0000003)return vec3(0.);
    float gain=min(light.y/lambert,1.4*(exp2(spec.w/2048.)-1.));
    vec3 energy=spec.rgb*(gain/8192.);
    return energy*LTC_Evaluate(n,eye,p,lobe,rectangle);
  }
  vec3 fixtureHighlights(int layer,vec4 lights,vec3 p,vec3 n,vec3 eye,float r,vec3 color){
    if(layer<0||max(lights.y,lights.w)<.00034||cabinFixtures<=.0||abs(dot(n,eye))>.99999)return vec3(0.);
    vec2 uv=LTC_Uv(n,eye,max(.085,r));
    vec4 a=texture2D(ltcCabinA,uv);
    vec2 b=texture2D(ltcCabinB,uv).xy;
    mat3 M=mat3(vec3(a.x,0,a.y),vec3(0,1,0),vec3(a.z,0,a.w));
    vec3 fresnel=color*b.x+(1.-color)*b.y;
    vec3 incident=oneFixture(layer,lights.xy,p,n,eye,M)+oneFixture(layer,lights.zw,p,n,eye,M);
    return clamp(incident,0.,64.)*fresnel*cabinFixtures;
  }
`
