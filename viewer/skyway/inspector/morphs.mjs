// Use the very same 16-bit cells for picking, rendering and shadows.
// The signed coordinate deltas and normal dictionary arrive from shapes.js.
import fs from 'node:fs/promises'

function sub(source,from,to){
  if(typeof from==='string'?!source.includes(from):!from.test(source))throw Error('Missing morph hook: '+from)
  return source.replace(from,()=>to)
}
const sample=`
  int n=morphTargetsTextureSize.y;
  int w=morphTargetsTextureSize.x;
  int i=morphTargetIndex*n+vertexIndex;
  uvec4 value=texelFetch(morphTargetsTexture,ivec3(i%w,i/w,0),0);
  if(offset==0)return vec4(vec3(ivec3(value.xyz)-ivec3(32768))*airfoilUnits[morphTargetIndex],0.);
  if(value.w==0u)return vec4(0.);
  i=MORPHTARGETS_COUNT*n+int(value.w)-1;
  ivec3 normalKey=ivec3(texelFetch(morphTargetsTexture,ivec3(i%w,i/w,0),0).xyz);
  return vec4(vec3(normalKey-ivec3(128))/63.5,0.);`.replace(/\n\s*/g,' ')

export function packedMorphs(){
  return {
    name:'a380-airfoil-layout',
    setup(builder){
      builder.onLoad({filter:/\/three\/build\/three\.module\.js$/},async({path})=>{
        let code=await fs.readFile(path,'utf8')
        code=sub(code,/let vertexDataCount = 0;[\s\S]*?morphTextures.set\( geometry, entry \);/,
          `if(!hasMorphPosition||!hasMorphNormals||hasMorphColors)throw Error('Unsupported animated mesh')
          const field=morphTargets[0].field
          const {width,height,data,count,units}=field
          const texture=new DataArrayTexture(data,width,height,1)
          texture.format=RGBAIntegerFormat
          texture.type=UnsignedShortType
          texture.internalFormat='RGBA16UI'
          texture.needsUpdate=true
          entry={count:morphTargetsCount,texture,units,size:new Vector2(width,count)}
          morphTextures.set(geometry,entry)`)
        code=sub(code,"program.getUniforms().setValue( gl, 'morphTargetsTextureSize', entry.size );",
          `program.getUniforms().setValue(gl,'morphTargetsTextureSize',entry.size)
           program.getUniforms().setValue(gl,'airfoilUnits',entry.units)`)
        code=sub(code,'uniform sampler2DArray morphTargetsTexture;',
          'uniform highp usampler2DArray morphTargetsTexture; uniform vec3 airfoilUnits[ MORPHTARGETS_COUNT ];')
        code=sub(code,/int texelIndex = vertexIndex \* MORPHTARGETS_TEXTURE_STRIDE[\s\S]*?return texelFetch\( morphTargetsTexture, morphUV, 0 \);/,sample)
        return {contents:code}
      })
    }
  }
}
