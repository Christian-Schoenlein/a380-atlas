// Run with FOLDER=build/flight7 after compiling the viewer.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {inflateSync} from 'node:zlib'
import {germanLabel as translate} from './lang/catalogue.js'

const folder = resolve(fileURLToPath(new URL('../..', import.meta.url)), process.env.FOLDER || 'build/skyway')
const read = file => readFileSync(resolve(folder, file))
const unpack = file => JSON.parse(inflateSync(read(file)))
const {data} = unpack('Atlas/stream/catalogue.bin')
const scan = unpack('sections/scan.bin')
const plate = unpack('plate/plate.bin')
const cinema = JSON.parse(read('cinema/index.json'))
const fields = [
  ...unpack('find.bin').flatMap(row => row.slice(1, 3)),
  ...cinema.gallery.flatMap(item => [item.title, item.group]),
  ...cinema.films.map(item => item.title),
  ...scan.parts.map(row => row[0]),
  ...scan.groups.map(row => row[0]),
  ...Object.values(plate.parts).flatMap(row => row.slice(1, 3)),
  ...plate.markers.flatMap(marker => [marker.label, marker.group, marker.note]),
  ...Object.values(data.scenes).flatMap(scene => [scene.title, ...scene.cameras.map(camera => camera.name)]),
  ...data.items.flatMap(item => [item.name, ...item.path]),
  ...data.assembly.families,
  ...data.assembly.groups.map(group => group.title),
  ...Object.keys(data.motion.keys),
  ...data.motion.shots.map(shot => shot.name),
  ...data.workshop.channels,
  ...Object.values(data.workshop.groups).map(group => group.title),
  ...Object.keys(data.departure.controls)
]

// Product names, unchanged German terms and component IDs are intentional.
const shared = /^(?:(?:P\d+ )?(?:E\d+ )?(?:[LR] |\d+ )?(?:Fan|Spinner|(?:Rolls-Royce )?Trent \d+)|First Class|Business Class|Premium Economy|Suite(?: \d+A)?|Sidestick|Decks|Zone \d+|Studio|Fan \d+|Rose|Arm(?:\.\d+)?)$/
const missing = new Set()
for (const raw of new Set(fields)) {
  const title = raw.trim().replace(/\s+/g,' ')
  const de = translate(title)
  assert.equal(translate(de), de, raw)
  assert.doesNotMatch(de, /undefined|#/, raw)
  // A full translation can rearrange or replace the individual components.
  const chunks = title.split(/( [•·] )/)
  if (chunks.map(translate).join('') !== de) continue
  for (const part of chunks) {
    if (/[a-z]/.test(part) && !shared.test(part) && translate(part) === part) missing.add(part)
  }
}
assert.deepEqual([...missing], [])
assert.equal(translate('Unknown part 007'), 'Unknown part 007')
assert.equal(translate('Running P42 E1 R IPC 05 • Rotor blades'), 'P42 E1 R in Betrieb IPC 05 • Laufschaufeln')
assert.equal(translate('Port • Cut skin'), 'Links • Aufgeschnittene Außenhaut')
assert.equal(translate('Bed 10A'), 'Bett 10A')
assert.equal(translate('Business · 1.98 m'), 'Business Class · 1,98 m')
assert.equal(translate('WLG–R 01 L Tyre • loaded'), 'WLG–R 01 L Reifen • Belastet')
console.log('German catalogue checked', fields.length, 'fields')
