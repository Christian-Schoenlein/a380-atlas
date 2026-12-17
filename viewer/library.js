// Group the actual camera markers into locations, with every frame used once.
import { inflate, unbase64 } from './decode.js'

export const A=JSON.parse(new TextDecoder().decode(inflate(unbase64(window.aircraftManifest))))
window.aircraftManifest=null
export const photos=window.aircraftPhotos
export const panos=window.aircraftPanoramas
export const shots={}
export const all=[]
export const seats=new Map()
export const normalize=s=>String(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim()
export const tidy=s=>s.replace(/^\d{2}\s{2,}/,'').replace(/^\d{2} • /,'').replace(/\s+/g,' ').trim()
const names={
  'Departure':'Climbing away', 'Hero':'Port quarter', 'Saloon':'First Class cabin', 'Apron':'From the apron',
  'Main panorama':'Along the main deck','Ladder':'Crew rest entrance',
  'Pallet':'Pallet freight','LD3':'LD3 containers', 'Welcome':'Upper landing',
  'Coffee':'Coffee station', 'Suite':'Ottoman and table', 'Premium':'Premium seat',
  'Reverse view':'From the tail', 'Pressure dome':'Rear pressure bulkhead',
  'Landing':'Over the stairs', 'Behind':'Tail cone', 'Portrait':'Head on',
  'First':'Window seat', 'Business':'Business Class seats','Economy':'Economy seats',
  'Inside the wing':'Open wing', 'Entrance':'Forward entrance','Seat 71A':'From 71A',
  'Accessible':'Accessible lavatory','Cabin lights':'Reading lights',
  'Crew rest':'Crew rest cabin', 'Flight deck':'From the observer seats',
  'Trent 970':'Rolls-Royce Trent 970','Thrust quadrant':'Thrust levers',
  'Uppers':'Upper deck', 'Fan':'Fan blades', 'Three levels':'Forward quarter',
  'Aisle 64':'Row 64', 'Aisle 84':'Row 84', 'Pilot lavatory':'Flight crew lavatory'
}
export const panoLabels={
  'Flight deck':'Flight deck', 'Entrance':'Main door', 'Stairs':'Forward stairs', 'Welcome':'Upper landing',
  'Saloon':'First Class','First washroom':'Washroom','Business aisle':'Business','Aft stair':'Rear stairs',
  'Premium aisle':'Premium','Main panorama':'Economy','Seat 71A':'Seat 71A','Carts':'Galley',
  'Crew rest':'Crew rest','LD3':'Freight','Trent 970':'Engine','Wing gear':'Landing gear'
}
export const groups=[]
export const key=(s,f)=>String(s).padStart(2,'0')+'-'+String(f).padStart(2,'0')
for(const [scene,s] of Object.entries(A.scenes)){
  for(const cam of s.cameras){
    const id=key(scene,cam.frame)
    shots[id]={...cam,id,scene,group:0,label:names[cam.name]||cam.name,...photos[id]}
  }
}
function range(scene,start=1,end=A.scenes[String(scene).padStart(2,'0')].cameras.length){
  return Array.from({length:end-start+1},(_,i)=>key(scene,i+start))
}
function chapter(label,...frames){
  const n=groups.length, ids=frames.flat()
  const item={label,items:ids,cover:ids[0],n}
  groups.push(item)
  ids.forEach((id,i)=>{
    const x=shots[id]
    if(!x||all.includes(id))throw new Error('Invalid tour frame '+id)
    Object.assign(x,{chapter:item,group:n,seq:i,search:normalize([x.label,x.name,label,A.scenes[x.scene].title].join(' '))})
    all.push(id)
  })
}
const place=(...ns)=>ns.map(f=>key(1,f))
chapter('Aircraft',key(2,1),range(1,1,14),range(1,69,80),range(2,2))
chapter('Cutaway',range(3))
if(A.assembly)chapter('Assembly',range(45))
if(A.workshop)chapter('Open panels',range(48))
chapter('Flight deck',range(1,48,53))
chapter('Three decks',range(4))
chapter('First Class',range(1,20,26))
chapter('Business',place(30,29,31,32))
if(A.beds){
  chapter('Full-length beds',range(46))
  chapter('Lights out',range(47))
}
chapter('Premium Economy',place(47,46))
chapter('Economy',place(43,41,42,40,44,36,39))
chapter('Upper deck',range(5),place(18,19,33,34,35))
chapter('Main deck',range(6),place(15,16,17,37,38))
chapter('Galley',place(27,28,45))
chapter('Crew rest',place(59,60,58,55,56,57,54),range(18))
chapter('Cargo',key(7,2),place(61,62,63),key(7,1),range(7,3))
chapter('Sections',range(20))
chapter('Boarding',range(19))
chapter('Trent 970',range(10),place(65,66))
chapter('Fan case',range(11))
chapter('Landing gear',range(12),place(64,67,68))
chapter('Airframe',range(8))
chapter('Wing',range(9))
chapter('High lift',range(22))
chapter('Avionics',range(13))
chapter('Wing box',range(14))
chapter('Tail compartment',range(15))
chapter('Empennage',range(16))
chapter('Cooling',range(17))
chapter('Cabin services',range(23))
chapter('Three-view',range(21))
if(A.flight){
  chapter('Cruise',range(24))
  chapter('Twilight',range(25))
  if(A.night)chapter('Night flight',range(27))
  chapter('Wheels up',range(26))
  if(A.travel){
    if(A.departure)chapter('Departure',range(50))
    chapter('Gear retraction',range(43))
    chapter('Undercarriage',range(44))
  }
}
if(A.rotor){
  chapter('Running engine',range(37))
  chapter('Inside the core',range(38))
  chapter('Engine cases',range(39))
  chapter('Three shafts',range(40))
}
if(A.anatomy){
  chapter('Nose to tail',range(41))
  chapter('Four engines',range(42))
}
if(all.length!==Object.keys(shots).length)throw new Error('Incomplete view register '+all.length)

export const partIDs=[...A.scenes['01'].items]
if(A.flight){
  for(const id of A.scenes['24'].items)if(id>=A.flight.start){
    const ob=A.items[id]
    if(/^(NU •|[BW]U–)/.test(ob.name))partIDs.push(id)
    ob.title=tidy(ob.name)
    ob.subtitle='In flight · '+tidy(ob.path[0])
  }
}
if(A.rotor){
  for(const i of A.scenes['39'].items)if(A.items[i].props.half!=='Near')partIDs.push(i)
}
if(A.travel){
  for(const i of A.scenes['44'].items)if(A.items[i].props?.system)partIDs.push(i)
}
if(A.beds)for(const e of Object.values(A.beds.eyes))partIDs.push(e.index)
if(A.workshop)for(let i=A.workshop.start;i<A.items.length;i++)partIDs.push(i)
for(const i of partIDs){
  const o=A.items[i]
  const station=o.props?.seat_id
  o.title=station?'Seat '+station:tidy(o.name)
  o.subtitle=station?o.props.travel_class+' · '+(o.path[0].includes('Upper')?'Upper':'Main')+' deck':tidy(o.path[0])
  if(o.props?.restFor){
    o.title='Bed '+o.props.restFor
    o.subtitle=(o.props.pair==='First'?'First':'Business')+' · '+o.props.length.toFixed(2)+' m'
  }
  o.search=normalize([o.name,...o.path,o.title,o.subtitle].join(' '))
  if(station)seats.set(station.toUpperCase(),i)
}
if(seats.size!==509)throw new Error('Seat index incomplete')
export const seatOrder=[...seats.keys()].sort((a,b)=>a.localeCompare(b,'en',{numeric:true}))
export const partsByMesh=new Map(partIDs.map(i=>[A.items[i].mesh,i]))
export function locationFor(i){
  const o=A.items[i]
  if(o.props?.seat_id)return o.path[0].includes('Upper')?'05-02':'06-02'
  const scenes=['10','11','12','13','14','15','16','17','09','18','08','07','05','06','23','03','01']
  if(A.workshop&&i>=A.workshop.start){
    const c=A.scenes['48'].cameras.find(v=>v.system===o.props.service)
    return key(48,c?c.frame:1)
  }
  if(A.beds&&i>=A.beds.start)return '46-01'
  if(A.travel&&i>=A.travel.start)return A.scenes['44'].items.includes(i)?'44-01':'43-01'
  if(A.anatomy&&i>=A.anatomy.start)return A.scenes['41'].items.includes(i)?'41-01':'42-01'
  if(A.rotor&&i>=A.rotor.start){
    if(A.items[i].props.half==='Near')return '39-01'
    if(A.items[i].props.layer==='Shaft')return '38-01'
    return '37-01'
  }
  if(A.flight&&i>=A.flight.start){
    if(A.scenes['26'].items.includes(i)&&/^(NU •|[BW]U–)/.test(o.name))return '26-01'
    return '24-01'
  }
  for(const id of scenes)if(A.scenes[id].items.includes(i))return id+'-01'
  return '02-01'
}
const active=new Map()
window.aircraftBlock=(key,encoded)=>active.get(key)?.done(encoded)
export function block(key){
  if(active.has(key))return active.get(key).task
  let done,fail
  const task=new Promise((yes,no)=>{done=yes;fail=no})
  active.set(key,{task,done})
  const el=document.createElement('script')
  el.async=true;el.src='Atlas/'+key+'.js'
  el.onerror=()=>fail(new Error('Cannot open '+el.src))
  el.onload=()=>fail(new Error('Invalid data in '+el.src))
  const clear=()=>{el.remove();active.delete(key)}
  task.then(clear,clear)
  document.head.append(el)
  return task
}
