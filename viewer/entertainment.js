// Linear material settings evaluated in the native 27 and 47 scenes.
// Panel brightness is driven independently of the choice of artwork.
// Negative atlas pages identify the untextured glass of a sleeping screen.
const dormant={key:'sleep',level:0,page:-2,pigment:[.0015,.0029,.0054],roughness:.194,metal:0}
const flat={key:'bed',level:0,page:-3,pigment:[.004025,.006512,.014444],roughness:.21,metal:.06}
const bright={key:'flight',level:.526*.76}
const low={key:'summit',level:.112*.76}

export function entertainment(name,night){
  const choice=night.screens[name]
  if(choice==='asleep')return name.startsWith('Bed • ')?flat:dormant
  if(choice==='summit')return low
  if(choice==='moon-clock'||choice==='north-atlantic')return bright
  return null
}

export function screenFinish(finishes){
  return finishes.findIndex(f=>f[11]>.5&&Math.abs(f[8]-.77)<1e-5&&Math.abs(f[4]-.24)<1e-5)
}
