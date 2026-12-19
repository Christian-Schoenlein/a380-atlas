import {de} from '../lang/core.js'
import {controlValue} from './layout.js'
import {dimmers,bagTabs,ndModes} from './systems.js'

export const t=(en,deutsch)=>de?deutsch:en
export const sections=[
  [t('Flight deck','Cockpit'),['deck','captain','fcu','efis','ois']],
  [t('Overhead','Decke'),['electric','apu','air','fuel','lights','interior','ignition']],
  [t('Console','Konsole'),['engines','thrust','brake','ecam','radio']],
  [t('Displays','Anzeigen'),['instruments','system','pilots','standby','airport','route','fuelPlan']]
]
export const stations={
  deck:t('Overview','Überblick'),captain:t('Captain’s seat','Kapitänssitz'),electric:t('Electrical power','Stromversorgung'),
  apu:t('Auxiliary power','Hilfstriebwerk'),air:t('Bleed air','Zapfluft'),fuel:t('Fuel pumps','Kraftstoffpumpen'),
  lights:t('Lights & signs','Licht und Zeichen'),interior:t('Interior lighting','Innenbeleuchtung'),ignition:t('Engine start','Zündung'),
  engines:t('Engine masters','Triebwerksschalter'),thrust:t('Thrust levers','Schubhebel'),
  brake:t('Brakes & flaps','Bremsen und Klappen'),instruments:t('Engine display','Triebwerksanzeige'),
  system:t('System display','Systemanzeige'),ecam:t('ECAM keys','ECAM-Tasten'),
  fcu:t('Flight control unit','Flugsteuerung'),efis:t('Navigation controls','Navigation'),
  pilots:t('Pilot instruments','Fluginstrumente'),ois:t('Electronic flight bag','Elektronische Bordmappe'),
  standby:t('Standby instruments','Standby-Instrumente'),route:t('Flight plan','Flugplan'),
  fuelPlan:t('Fuel prediction','Verbrauchsprognose'),airport:t('Airport map','Flughafenkarte'),radio:t('Radio panel','Funkgerät')
}

const steps={
  ext1:[t('Connect ground power','Bodenstrom einschalten'),'EXT 1'],
  apu:[t('Power up the APU','APU einschalten'),'MASTER SW'],
  apuBat:[t('Connect the APU battery','APU-Batterie einschalten'),'APU BAT'],
  start:[t('Start the APU','APU starten'),'START'],
  apuWait:[t('APU starting','APU läuft an'),'APU'],
  apuCool:[t('APU winding down','APU läuft aus'),'APU'],
  bleed:[t('Supply starter air','Zapfluft einschalten'),'APU BLEED'],
  beacon:[t('Switch on the beacon','Warnlicht einschalten'),'BEACON'],
  mode:[t('Select ignition','Zündung einschalten'),'IGN START'],
  park:[t('Set the parking brake','Parkbremse anziehen'),'PARK BRK'],
  spooling:[t('Engines starting','Triebwerke laufen an'),'N1'],
  cool:[t('Engine winding down','Triebwerk läuft aus'),'N1'],
  normal:[t('Return to normal','Zurück auf Normalbetrieb'),'NORM'],
  running:[t('All four engines running','Alle vier Triebwerke laufen'),t('Free play','Freies Spiel')]
}
const labels={
  fd:t('Flight director','Flugdirektor'),autoThrust:t('Auto thrust','Automatischer Schub'),
  spd:t('Speed','Tempo'),hdg:t('Heading','Kurs'),alt:t('Altitude','Höhe'),vs:t('Vertical speed','Steigrate'),
  qnh:'QNH',range:t('Range','Reichweite'),flaps:t('Flaps','Landeklappen'),spoilers:t('Speed brake','Störklappen'),
  brightness:t('Display brightness','Helligkeit'),flood:t('Flood lights','Flutlicht'),park:t('Parking brake','Parkbremse'),
  thrust:t('All engines','Alle Triebwerke'),nextPage:t('Next system','Nächstes System'),
  mode:t('Ignition','Zündung'),beacon:t('Beacon','Warnlicht'),strobe:t('Strobe','Blitzlicht'),
  nav:t('Navigation lights','Positionslichter'),taxi:t('Taxi lights','Rolllicht'),nose:t('Nose light','Buglicht'),
  landing:t('Left landing light','Landescheinwerfer links'),landingR:t('Right landing light','Landescheinwerfer rechts'),
  turn:t('Turnoff lights','Abrollscheinwerfer'),
  storm:t('Storm lights','Gewitterlicht'),lampTest:t('Lamp test','Lampentest'),
  glare:t('Glare shield','Blendrahmen'),consoleLevel:t('Console','Konsole'),domeLevel:t('Dome light','Deckenlicht'),
  washer:t('Windscreen wash','Scheibenwäsche'),wiper:t('Right wiper','Wischer rechts'),
  bagPage:t('Page','Seite'),bagLight:t('Brightness','Helligkeit'),contrast:t('Contrast','Kontrast'),
  'bag:FLIGHT':t('Flight','Flug'),'bag:TAKEOFF':t('Takeoff','Start'),'bag:LANDING':t('Landing','Landung'),
  'bag:AIRPORT':t('Airport','Flughafen'),'bag:DOCS':t('Documents','Dokumente'),
  'map:MAP':t('Map','Karte'),'map:ARPT':t('Overview','Übersicht'),'map:RWY':t('Runway','Startbahn'),
  'map:TWY':t('Taxiway','Rollweg'),'map:STAND':t('Stand','Position'),'map:EXIT':t('Exit map','Karte verlassen'),
  ndMode:t('Map mode','Kartenmodus'),
  'nd:CSTR':t('Constraints','Höhenvorgaben'),'nd:WPT':t('Waypoints','Wegpunkte'),
  'nd:VORD':t('VOR stations','VOR-Stationen'),'nd:NDB':t('NDB beacons','NDB-Funkfeuer'),
  'nd:ARPT':t('Airports','Flughäfen'),'nd:WX':t('Weather radar','Wetterradar'),
  'nd:TERR':t('Terrain','Gelände'),'nd:TRAF':t('Traffic','Verkehr'),
  'nd:VOR1':t('Bearing 1','Peilung 1'),'nd:VOR2':t('Bearing 2','Peilung 2'),
  'nd:LS':t('Landing system','Landesystem'),'nd:VV':t('Vertical view','Höhenprofil'),
  dome:t('Dome light','Deckenlicht'),belts:t('Seat belt sign','Anschnallzeichen'),apu:'APU MASTER',
  apuBat:'APU BAT',bleed:'APU BLEED',start:'APU START'
}
for(let n=1;n<=4;n++){
  steps['eng'+n]=[t('Start engine ','Triebwerk ')+n+t('',' starten'),'ENG MASTER '+n]
  steps['idle'+n]=[t('Set idle thrust','Auf Leerlauf stellen'),t('Lever ','Hebel ')+n]
  steps['main'+n]=[t('Switch on fuel pump ','Pumpe ')+n+t('',' einschalten'),'MAIN '+n]
  for(const [k,name] of Object.entries({bat:'BAT',ext:'EXT',gen:'GEN',main:'MAIN',apuGen:'APU GEN',air:'ENG BLEED',pack:'PACK',
    eng:t('Engine','Triebwerk'),thrust:t('Thrust','Schub')}))labels[k+n]=name+' '+n
}
export const stepText=id=>steps[id]||[id,'']
for(let i=1;i<=3;i++){
  labels['radio:swap'+i]=t('Swap VHF ','VHF tauschen ')+i
  labels['radio:select'+i]=t('Select VHF ','VHF wählen ')+i
}
labels['radio:erase']=t('Delete digit','Ziffer löschen')
labels['radio:clear']=t('Clear entry','Eingabe löschen')
export const controlName=id=>labels[id]||id.replace(/^(sd|radio):/,'')
export const targetId=id=>id==='normal'?'mode':id.startsWith('idle')?'thrust'+id.slice(-1):id
export const waiting=id=>['spooling','cool','apuWait','apuCool'].includes(id)
export function valueText(state,id){
  if(id.startsWith('radio:')){
    const r=state.radio
    return r.input||r.standby[r.selected]
  }
  const value=controlValue(state,id)
  if(id==='thrust'){
    const [first,...rest]=state.engines
    if(rest.some(e=>Math.abs(e.thrust-first.thrust)>.005))return t('Split','Getrennt')
    return Math.round(first.thrust*100)+'%'
  }
  if(id.startsWith('thrust')||Object.hasOwn(dimmers,id))return Math.round(value*100)+'%'
  if(id==='mode')return state.mode
  if(id==='wiper')return [t('Off','Aus'),t('Slow','Langsam'),t('Fast','Schnell')][value]
  if(id==='bagPage')return controlName('bag:'+bagTabs[value])
  if(id==='ndMode')return ndModes[value]
  if(id.startsWith('nd:'))return value?t('On','Ein'):t('Off','Aus')
  if(id==='start'&&state.apu.available)return 'AVAIL'
  if(id==='flaps')return ['0','1+F','2','3','FULL'][value]
  if(id==='spoilers')return value*25+'%'
  if(id==='hdg')return String(value).padStart(3,'0')+'°'
  if(id==='range')return value+' NM'
  if(id==='spd')return value+' kt'
  if(id==='vs')return value+' ft/min'
  if(id==='alt')return value+' ft'
  if(id==='qnh')return value+' hPa'
  return typeof value==='boolean'?value?'ON':'OFF':String(value)
}
export function waitingText(state,id){
  if(id.startsWith('apu'))return 'EGT  ·  '+Math.round(state.apu.egt)+' °C'
  const pair=state.engines.map((e,i)=>e.phase==='light'||e.phase==='crank'||e.phase==='stop'?i+1:null).filter(Boolean)
  return (pair.length?'ENG '+pair.join(' + '):'N1')+'  ·  '+state.engines.filter(e=>e.phase==='run').length+' / 4 '+t('running','in Betrieb')
}
