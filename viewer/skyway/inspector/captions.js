// Short names for the camera controls. Retain the full captions on cards,
// in the location picker and in the control's accessible name.
const mobile=matchMedia('(max-width:735px)')
const compact=new Map(Object.entries({
  'From the observer seats':'Flight deck',
  'Along the main deck':'Main deck aisle',
  'Rolls-Royce Trent 970':'Trent 970',
  'Stepped cockpit glazing':'Flight deck glass',
  'Wing from the aft cabin':'Wing view',
  'Business Class seats':'Business seats',
  'Complete main gear':'Main gear',
  'Business at altitude':'Business cabin',
  'Twenty main wheels':'20 main wheels',
  'From the threshold':'Doorway',
  'The forward stations':'Forward stations',
  'Suspended cabins':'Cabin layers',
  'Under the staircase':'Under the stairs',
  'Belly heat exchangers':'Heat exchangers',
  'Crew rest entrance':'Crew rest entry',
  'Flight crew lavatory':'Pilot lavatory',
  'Accessible lavatory':'Accessible WC',
  'Ottoman and table':'Ottoman',
  'Across three decks':'Three decks',
  'Between the wing skins':'Inside the wing',
  'Across the centreline':'Centreline',
  'Cargo and crew spaces':'Cargo & crew',
  'Rear pressure bulkhead':'Pressure dome',
  'Above the centre box':'Centre box',
  'Wing and body gear':'Wing & body gear',
  'Port wing assembly':'Port wing',
  'Raised spoiler ram':'Spoiler ram',
  'Rib lightening holes':'Rib cutouts',
  'Slat tracks extended':'Slat tracks',
  'Inboard droop nose':'Droop nose',
  'Line replaceable units':'Avionics units',
  'Attachment sockets':'Mount sockets',
  'Economy over baggage':'Above baggage',
  'Engines and pylons':'Engines & pylons',
  'Fan and inboard slats':'Fan & slats',
  'Fan disc and splitter':'Fan & splitter',
  'Four open nacelles':'Open nacelles',
  'Eight compressor stages':'Compressor',
  'Five turbine stages':'Turbine stages',
  'Three concentric shafts':'Three shafts',
  'Tail bearing carrier':'Tail bearing',
  'Compressor discharge':'Compressor exit',
  'Bare engine and nacelle':'Core & nacelle',
  'Starter and gearbox':'Starter & gears',
  'Linen and webbing':'Linen & webbing',
  'Electrohydrostatic drive':'Electric actuator',
  'Flight deck module':'Flight deck',
}))
export function installCaptions(title){
  function show(full){
    title.dataset.full=full
    title.textContent=mobile.matches?compact.get(full)||full:full
  }
  mobile.addEventListener('change',()=>show(title.dataset.full??title.textContent))
  return show
}
