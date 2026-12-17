// The Metal backend can spend over a second at the first draw of these
// materials, even with KHR_parallel_shader_compile. Select their final
// layout before showing the interactive preview. Each shader already
// treats empty bounds as missing light, so only uniforms change later.
export function studyLayout(stage,key,angular){
  const limit=stage.renderer.capabilities.maxTextureSize
  const w=Math.min(limit,4096)
  const {studies,casing,scatter}=stage.radiance.meta
  const field=studies?.[key]
  if(!field?.sources)return null
  const {n,grid:[x,y,z],sources}=field
  if(x*y+y*z+z*x+Math.ceil((18+2*sources)/8)*n>w*limit)return null
  const options=window.LIGHT_TUNE||{}
  const directional=angular&&options.casing!==false&&casing?.[key]?.bank===3&&n<=2*w*limit
  const broad=angular&&options.scatter!==false&&scatter?.[key]?.length<=limit*limit
  return {casing:directional,scatter:broad,dispose(){}}
}

export function rotatingLayout({foils,drums}){
  const options=window.LIGHT_TUNE||{}
  if(!foils||options.foils===false)return null
  const rows={}
  for(const field of [options.rotating!==false&&foils,options.drums!==false&&drums]){
    if(field)for(const name in field.rows)rows[name]=field
  }
  return {rows,raw:[],dispose(){}}
}
