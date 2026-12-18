import {de} from '../lang/core.js'

export const launch = {
  id:'launch', title:de?'Trailer':'Launch trailer', duration:'0:45',
  poster:'story/poster.webp', file:'story/launch-rotation.mp4'
}

// Choose a camera cut once when opening. Rotating a phone during playback must
// not start a second download, lose the playhead or change the soundtrack.
export function trailer(player) {
  const vertical = matchMedia('(orientation:portrait) and (max-width:980px)').matches
  player.poster = vertical ? 'story/poster-tall.webp' : launch.poster
  for (const language of (de ? ['de','en'] : ['en','de'])) {
    const track = document.createElement('track')
    track.kind = 'captions'
    track.label = language === 'de' ? 'Deutsch' : 'English'
    track.srclang = language
    track.src = 'trailer-rotation-' + language + '.vtt'
    player.append(track)
  }
  player.src = vertical ? 'story/vertical-rotation.mp4' : launch.file
  return vertical
}
