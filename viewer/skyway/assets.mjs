import {fileURLToPath} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'

const repo=fileURLToPath(new URL('../..',import.meta.url))
const offline=path.join(repo,'output/A380 Light')
export const work=path.join(repo,'build/skyway')
export const source=path.join(repo,'viewer/skyway')
export const parts={
  'Atlas/stream':path.join(work,'compact/Atlas/stream'),
  'Atlas/transfer':path.join(work,'transfer/Atlas/transfer'),
  ...Object.fromEntries(['Gallery','4K','Panoramas','Rest','Sightlines','pdf','Atlas/Outside','Atlas/Cutaway',
     'A380 - Assembly.mp4','A380 - Cabin walk.mp4','A380 - Departure.mp4','A380 - In motion.mp4']
   .map(dir=>[dir,path.join(offline,dir)]))
}
export const terrain=['mont-blanc.dem','alpine.webp','chamonix.webp','bossons.webp','arve.bin','chalets.bin','harbour.webp','cloud-deck.webp',
  'skyline.bin','boroughs.bin','blocks.bin','yards.webp','cabin-glass.webp','traffic.bin','quays.webp','stars.webp','cells.webp','streets.webp','canopy.webp','porches.webp']
export const generated=['air','dawn','decks','details','entertainment','covers','plate','sections','cinema','line','share.jpg','touch.png','takes','story']
export async function connect(){
  for(const [dir,src] of Object.entries(parts)){
    await fs.access(src)
    const link=path.join(work,dir)
    await fs.mkdir(path.dirname(link),{recursive:true})
    try{
      const bound=await fs.realpath(link)
      if(dir==='Atlas/stream'&&bound===path.join(work,'stream/Atlas/stream')&&(await fs.lstat(link)).isSymbolicLink()){
        const next=link+'.updated'
        await fs.symlink(path.relative(path.dirname(link),src),next)
        await fs.rename(next,link)
      }else if(bound!==await fs.realpath(src))throw Error('Different working asset: '+link)
    }catch(error){
      if(error.code!=='ENOENT')throw error
      await fs.symlink(path.relative(path.dirname(link),src),link)
    }
  }
}
export async function licenses(dest){
  const files=['three/LICENSE','meshoptimizer/LICENSE.md','fflate/LICENSE','uqr/LICENSE']
  const content=await Promise.all(files.map(async file=>file.split('/')[0]+'\n\n'+await fs.readFile(path.join(repo,'viewer/node_modules',file),'utf8')))
  content.push(await fs.readFile(path.join(repo,'docs/Octicons.txt'),'utf8'))
  content.push(await fs.readFile(path.join(repo,'docs/Terrain.txt'),'utf8'))
  content.push('Explore and both launch trailers · “Rotation”\nEdited from music generated with Eleven Music v2. Aircraft and cabin effects by A380 Atlas.\nhttps://elevenlabs.io/music-terms')
  content.push('Interactive flight deck · Sound effects\nEdited and mixed for A380 Atlas from effects generated with ElevenLabs Sound Effects v3.\nhttps://elevenlabs.io/sound-effects')
  content.push('Earlier score · “Positive Climb”\nRendered with FluidSynth and MuseScore General.\n\n'+await fs.readFile(path.join(repo,'docs/MuseScore-General.txt'),'utf8'))
  await fs.writeFile(path.join(dest,'Notices.txt'),content.join('\n\n'))
  const sections=await Promise.all([process.env.FLIGHT7_ASSETS==='1'?path.join(repo,'SOURCES.md'):path.join(offline,'Sources.md'),path.join(source,'inflight/References.md')].map(file=>fs.readFile(file,'utf8')))
  await fs.writeFile(path.join(dest,'References.txt'),sections.join('\n\n'))
}
