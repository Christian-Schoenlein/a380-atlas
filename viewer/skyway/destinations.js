// Curated entrances to the full catalogue. The search index is fetched only
// on demand. A marker takes the visitor to its original 3D camera.
export const highlights=[
  ['Flight','flight','24-21','aircraft sky orbit airplane flying'],
  ['Cutaway','cutaway','cutaway','reveal inside slice'],
  ['Assembly','assembly','assembly','exploded parts take apart'],
  ['Full model','model/02-01','02-01','orbit 3D parked model all parts airfield airport'],
  ['Flight deck','model/25-15','25-15','pilot captain cockpit'],
  ['Cabin walk','walk','01-42','walk tour boarding'],
  ['Open engine','model/37-01','37-01','rotate fan trent'],
  ['Cross sections','scan','scan','slice scanner scan'],
  ['Seat map','decks','decks','layout plan seats cabins sit'],
  ['Annotated cutaway','plate','plate','24K atlas notes parts'],
  ['Departure','model/50-01','50-01','take-off climb landing gear animation'],
  ['Replay intro','tour','25-21','start animation opening tour play']
]
export const cabin=[
  ['Cabin walk','walk','01-42','walk tour'],
  ['Seat map','decks','decks','seating plan'],
  ['Boarding pass','pass','25-09','flight ticket passenger name invitation share boarding pass Bordkarte Flugticket einladen teilen'],
  ['Flight deck','model/25-15','25-15','cockpit pilot captain'],
  ['Start engines','cockpit','25-16','interactive cockpit switches engine startup simulator guided free play Cockpit Triebwerke starten'],
  ['360° views','pano/01-16','01-16','panoramas'],
  ['First Class','model/24-17','24-17','luxury seat'],
  ['Business','model/24-18','24-18','aisle seat'],
  ['Premium Economy','model/01-47','01-47','premium seats'],
  ['Economy','model/24-19','24-19','aisle seats'],
  ['Window seat','sit/71A/25-01','25-13','71A twilight sit'],
  ['Lights out','bed/1A/27-01','47-01','night suite bed sleep'],
  ['Main deck','model/06-01','06-01','deck floor'],
  ['Upper deck','model/05-01','05-01','deck floor'],
  ['Forward stairs','model/01-17','01-17','staircase'],
  ['Rear stairs','model/01-35','01-35','spiral staircase'],
  ['Galley','model/01-27','01-27','coffee kitchen service catering'],
  ['Washroom','model/01-25','01-25','lavatory bathroom rest room'],
  ['Crew rest','model/01-59','01-59','berths bunk'],
  ['Cargo hold','model/01-61','01-61','storage freight bags luggage suitcases bags containers']
]
export const systems=[
  ['Full model','model/02-01','02-01','all camera views'],
  ['Open panels','model/48-01','48-01','workshop maintenance access hatches'],
  ['Assembly','model/45-01','45-01','exploded technical'],
  ['Moving parts','motion/1','50-07','mechanisms animation'],
  ['Start engines','cockpit','25-16','interactive cockpit switches engine startup simulator guided free play Cockpit Triebwerke starten'],
  ['Trent 970','model/37-01','37-01','engine fan core'],
  ['Three shafts','model/40-01','40-01','rotors engine'],
  ['Landing gear','model/44-01','44-01','retraction lights wheels tyres'],
  ['Airframe','model/08-01','08-01','structure ribs'],
  ['Wing','model/09-01','09-01','lift slats winglet'],
  ['Wing box','model/14-01','14-01','structure systems'],
  ['Avionics','model/13-01','13-01','radar electrical'],
  ['Tail bay','model/15-01','15-01','APU auxiliary power'],
  ['Empennage','model/16-01','16-01','stabilizer tail'],
  ['Cabin systems','model/23-01','23-01','service duct'],
  ['Cooling','model/17-01','17-01','climate'],
  ['Climb','model/43-01','43-01','gear stow'],
  ['Flight controls','model/50-10','50-10','pilot thrust lever'],
  ['Engines','model/42-01','42-01','pylon four']
]
export const library=[
  ['Launch trailer','films/launch','trailer','film movie trailer video 45 seconds watch ansehen'],
  ['Behind the build','build','build','making of reconstruction project rendering AI Codex story how it was made lighting Blender Entstehung Projekt Hintergrund KI Bau Beleuchtung'],
  ['Gallery','gallery','25-09','all images original 4K photographs photo'],
  ['Films','films','50-14','video movie watch'],
  ['Annotated cutaway','plate','plate','atlas 24k'],
  ['Drawings','profile','profile','elevation orthographic scale blueprint'],
  ['Cross sections','scan','scan','scanner slices'],
  ['Deck plans','decks','decks','map seating'],
  ['Panoramas','pano/01-16','01-16','360 degrees'],
  ['About','about','25-03','project sources specifications credit information PDF downloads']
]
export const directory={highlights,cabin,systems,library}
export const labels={highlights:'Explore',cabin:'Inside',systems:'Engineering',library:'Library'}
export function selectedArea({code,x,z,y}){
  const routes={
    nose:['Nose gear','model/01-64'],fin:['Vertical tail','model/16-01'],rad:['Weather radar','model/13-02'],
    av:['Avionics','model/13-01'],flight:['Flight deck','model/25-15'],pilot:['Crew berth','model/01-55'],
    stairs:['Forward stairs','model/01-17'],spiral:['Rear stairs','model/01-35'],crew:['Crew rest','model/01-59'],
    water:['Cabin systems','model/23-01'],aerial:['Airframe','model/08-01'],hold:['Cargo hold','model/01-61'],
    power:['Auxiliary power','model/15-02'],cool:['Cooling','model/17-01'],box:['Wing box','model/14-01'],
    bulk:['Tail bay','model/15-01'],exh:['Auxiliary power','model/15-02']
  }
  if(routes[code])return routes[code]
  if(/^engine|^cowl/.test(code))return ['Trent 970','model/37-01']
  if(code.startsWith('pylon'))return ['Engine pylon','model/25-07']
  if(/^wing|^cap/.test(code))return ['Inside the wing','model/09-01']
  if(/^tail/.test(code))return ['Tailplane','model/16-01']
  if(/^[bw][tb][LR]$/.test(code))return ['Landing gear','model/44-01']
  if(x>60)return ['Tail bay','model/15-01']
  if(x<5.2)return z>5?['Flight deck','model/25-15']:['Avionics','model/13-01']
  if(code.startsWith('LD')||z<5.1)return ['Cargo hold','model/01-61']
  if(z>7.84)return x<15?['First Class','model/24-17']:x<43?['Business Class','model/24-18']:['Upper deck','model/05-01']
  return x<18?['Premium Economy','model/01-47']:['Economy','model/24-19']
}
