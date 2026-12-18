// On a slow connection give the wide shots more time. The sky, wake,
// navigation lights and fans stay on their own continuous clock. At normal
// rates, and once the buffers are resident, the camera runs at exactly 1×.
import {cuts,stages as shots,sequence} from './launch.js'
export {sequence}
const clock=()=>performance.now()*.001

// Give slow downloads their extra time on the quieter parts of the path.
// Each row has an eased entry, a rapid move and an eased exit. Integrating
// the weight lets us budget the exact amount of slower travel left before
// every asset deadline, even after a seek. Keep a little leeway throughout
// the move so an actual delay at the windshield can still slow the clock.
const passes=[
  [4.86, 5.53, 7.65, 8.57, .927],
  [13.66, 14.15, 14.55, 14.79, .68],
  [cuts.wide-.46, cuts.wide-.04, cuts.cockpit, cuts.cockpit+.6, .98]
]
function ramp(t,a,b){
  if(t<=a)return 0
  if(t>=b)return t-(a+b)*.5
  const x=(t-a)/(b-a)
  return (b-a)*x*x*x*(1-.5*x)
}
function flexible(t){
  let span=t
  for(const [a,b,c,d,weight] of passes)span-=weight*(ramp(t,a,b)-ramp(t,c,d))
  return span
}
const schedule=shots.map(([key,mb,by])=>[key,mb,by,flexible(by)])

export function pace(loaded,aircraftStart){
  const starts=new Map()
  const arrival=performance.getEntriesByName(new URL('./air/cruise.jet?flight=2',location.href).href).at(-1)
  // The aircraft can preload before the player starts, or wait in a
  // queue before the browser starts timing its transfer. Count both.
  const elapsed=arrival&&arrival.responseEnd>arrival.startTime
    ?(arrival.responseEnd-Math.min(aircraftStart*1000,arrival.startTime))*.001
    :clock()-aircraftStart
  let seconds=Math.min(3,elapsed/1.94)
  let velocity=0
  const overhead=new Map()
  function reset(coldScore=false){
    velocity=0
    overhead.clear()
    // On the first click the browser also streams the score. Charge
    // only the part that overlaps the bank to that request. The rest
    // shares bandwidth with the decks. Replays use the resident track.
    if(!coldScore||loaded.has('decks'))return
    const scoreMB=1.47
    const spent=starts.has('bank')?clock()-starts.get('bank'):0
    const bank=loaded.has('bank')?0:Math.min(scoreMB,Math.max(0,shots[0][1]-spent/Math.max(.001,seconds)))
    overhead.set('bank',bank)
    overhead.set('decks',scoreMB-bank)
    if(tight(0))overhead.set('decks',scoreMB-bank+.265) // Optional opening cue
  }
  function begin(key){starts.set(key,clock())}
  function end(key){
    const row=shots.find(a=>a[0]===key)
    const speed=(clock()-starts.get(key))/(row[1]+(overhead.get(key)||0))
    if(key!=='window'&&speed>0&&Number.isFinite(speed))seconds=.2*seconds+.8*speed
    starts.delete(key)
  }
  // The workers load in sequence. Forecast when the last asset a phrase
  // needs will arrive, keeping a positive wait until it is actually ready.
  function waitFor(key){
    if(loaded.has(key))return 0
    let remaining=0
    const now=clock()
    for(const [id,mb] of schedule){
      if(loaded.has(id))continue
      const spent=starts.has(id)?now-starts.get(id):0
      const estimate=((mb+(overhead.get(id)||0))*seconds+.045)*1.03
      // An overdue transfer can mean the link just slowed down. Reserve
      // time across the shot instead of reaching a standstill at its end.
      const late=Math.min(6,(spent-estimate-.4)*.85)
      remaining+=Math.max(.09,estimate-spent,late)
      if(id===key)break
    }
    return remaining
  }
  function tight(t){
    return schedule.some(([key,,by])=>by>t&&waitFor(key)>.90*(by-t))
  }
  function softLimit(t,dt){
    if(t>=cuts.window||loaded.size===shots.length&&velocity>=.9999)return 1
    let multiplier=1,remaining=0
    const now=clock()
    const here=flexible(t)
    const weight=(flexible(t+.01)-here)*100
    for(const [key,mb,by,budget] of schedule){
      if(loaded.has(key)||t>=by)continue
      const spent=starts.has(key)?now-starts.get(key):0
      const estimate=(mb+(overhead.get(key)||0))*seconds
      // The audio and geometry can receive different network priorities.
      // Allow one extra tenth on the shared requests until we have a sample.
      const margin=overhead.has(key)?1.135:1.035
      remaining+=Math.max(.028,(estimate+.048)*margin-spent)
      const extra=remaining-(by-t)
      if(extra>0){
        const stretch=extra*weight/Math.max(1e-7,budget-here)
        multiplier=Math.min(multiplier,1/(1+stretch))
      }
      if(spent>estimate&&spent<10)multiplier=Math.min(multiplier,Math.max(0,by-t)*3.1)
    }
    const target=Math.max(.12,multiplier)
    if(!velocity)velocity=target
    else velocity+=(target-velocity)*(1-Math.exp(-dt*(target>velocity?6:11)))
    if(velocity>.9999)velocity=1
    return velocity
  }
  return {begin,end,softLimit,reset,waitFor,tight}
}
