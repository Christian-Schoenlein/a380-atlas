import * as T from 'three'
import {unzlibSync} from 'fflate'

// Shared geometry for the launch edit and the interactive article.
export async function outlines(signal) {
  const response = await fetch('story/wire.bin', {signal})
  if (!response.ok) throw Error('Cross sections unavailable')
  // Native streaming inflation keeps the large packet off the animation thread.
  const rows = typeof DecompressionStream === 'function' && response.body
    ? new Uint8Array(await new Response(response.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer())
    : unzlibSync(new Uint8Array(await response.arrayBuffer()))
  signal?.throwIfAborted()
  if (!rows.length || rows.length % 16) throw Error('Incomplete line packet')
  const length = rows.length / 8
  const data = new Int16Array(length * 4)
  for (let k = 0; k < 4; k++) {
    let n = 0
    const base = k * 2 * length
    for (let i = 0; i < length; i++) {
      n += rows[base + i] + (rows[base + length + i] << 8)
      data[i * 4 + k] = n
    }
  }
  const buffer = new T.InterleavedBuffer(data, 4)
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.InterleavedBufferAttribute(buffer, 3, 0))
  geometry.setAttribute('family', new T.InterleavedBufferAttribute(buffer, 1, 3))
  return geometry
}
