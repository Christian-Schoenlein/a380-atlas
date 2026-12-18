// One lossless file keeps the short impacts and eight loop boundaries
// sample-exact. Decode at the native rate, independent of the output device.
export const flightDeckAudio='air/flight-deck-fcd7263482.flac'
const rate=24000
const lengths={
  key:7957,button:11165,toggle:8943,lever:20568,
  power:19320,dial:6394,click:6102,selector:10959,
  slide:17064,chime:40899,valve:69474,ignition:57602,
  fans:73246,vent:73419,apu:84122,starter:63979,
  core:102122,fan:84279,rush:79904,buzz:42181
}

async function unpack(){
  const response=await fetch(flightDeckAudio)
  if(!response.ok)throw Error('Missing flight deck audio')
  const bytes=await response.arrayBuffer()
  const decoder=new OfflineAudioContext(1,1,rate)
  const track=await decoder.decodeAudioData(bytes)
  const data=track.getChannelData(0)
  const sounds=new Map()
  let offset=0
  for(const [name,length] of Object.entries(lengths)){
    const buffer=decoder.createBuffer(1,length,rate)
    buffer.copyToChannel(data.subarray(offset,offset+length),0)
    sounds.set(name,buffer)
    offset+=length
  }
  if(track.sampleRate!==rate||data.length!==offset)throw Error('Unexpected flight deck audio length')
  return sounds
}

// No playback context until a gesture. A missing file, old browser or
// network error leaves the procedural sound in place. Retry on next entry.
let cached
export function loadSounds(){
  return cached??=unpack().then(sounds=>cached=sounds).catch(()=>{cached=null;return null})
}
