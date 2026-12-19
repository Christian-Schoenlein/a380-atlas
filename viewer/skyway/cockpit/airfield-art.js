import * as T from 'three'

// One mipmapped sheet for the fine details visible from the captain's
// seat. Paint onto the actual surfaces so windows and stencils never
// compete with the airframe for depth, even at full zoom on a phone.
export const sheet=[2048,1024]

export function apronArt(random){
  const c=document.createElement('canvas')
  ;[c.width,c.height]=sheet
  const g=c.getContext('2d',{alpha:true})
  const rect=(x,y,w,h,paint)=>{
    g.fillStyle=paint
    g.fillRect(x,y,w,h)
  }
  const shade=(y,h,...stops)=>{
    const gradient=g.createLinearGradient(0,y,0,y+h)
    stops.forEach((s,i)=>gradient.addColorStop(i/(stops.length-1),s))
    return gradient
  }
  const shape=(d,paint)=>{
    g.fillStyle=paint
    g.fill(new Path2D(d))
  }
  const type=(x,y,text,height,paint)=>{
    g.font='bold '+height+'px sans-serif'
    g.fillStyle=paint
    g.fillText(text,x,y)
  }
  // 36 m short-haul fuselage unwrapped from crown to keel. Both flanks
  // share this profile. Lettering goes on the gate, not the mirrored skin.
  rect(0,0,2048,352,'#f8f8f6')
  for(let i=0;i<53;i++){
    const u=i*34.7+128
    rect(u,0,1.3,352,i%6===0?'#dce0e2':'#eef0f1')
    rect(u+2,0,1,352,'#fff')
  }
  for(const v of [75,103,158,198,226,268])rect(0,v,2048,1,'#e4e6ea')
  shape('M0 242 Q380 265 1330 233 Q1510 227 1690 80 L2048 66 V352 H0Z','#c2cbd2')
  shape('M1320 352 Q1610 260 1720 0 H2048 V352Z','#132b4e')
  shape('M1455 283 Q1660 132 1756 0 H1775 Q1652 151 1455 283','#619aa9')
  // Flight deck surrounds follow the changing diameter of the nose.
  shape('M66 4 L97 69 L149 86 L204 90 L202 119 L114 124 L56 100Z','#525e69')
  shape('M68 4 L96 70 L117 77 L111 121 L58 98Z','#122239')
  shape('M122 78 L169 89 L168 117 L115 121Z','#22334b')
  shape('M172 89 L199 92 L198 116 L172 117Z','#142337')
  for(const [x,w,h] of [[230,50,94],[836,33,63],[881,33,63],[1555,49,94]]){
    const y=h===94?110:115
    g.strokeStyle='#7b8791'
    g.lineWidth=2
    g.beginPath()
    g.roundRect(x,y,w,h,7)
    g.stroke()
    rect(x+8,y+40,w-16,3,'#828f97')
    rect(x+7,y-7,w-14,4,'#a04735')
    rect(x+6,y+38,8,2,'#ac523c')
    rect(x+5,y+h+3,w-10,1.8,'#626974')
    rect(x+w/2-5,y+14,11,13,'#324355')
  }
  const porthole=shade(122,21,'#192942','#0e1929','#3a4b67')
  for(let i=0;i<36;i++){
    const x=314+i*34.25
    if(x>823&&x<930)continue
    for(const n of [3,0]){
      g.fillStyle=n?'#b4bfc6':porthole
      g.beginPath()
      g.roundRect(x-7-n,122-n,14+2*n,21+2*n,6+n)
      g.fill()
    }
    const r=random()
    if(r>.79)rect(x-6,122,12,r>.94?20:7,'#c7cace')
    rect(x-5,144,10,1.3,'#e8effb')
  }
  for(const x of [349,1244]){
    rect(x,205,149,59,'#969fa9')
    rect(x+2,207,145,55,'#e3e5e6')
    rect(x+83,224,21,5,'#666975')
  }
  // Livery, flag, access ports and an emergency exit arrow.
  shape('M211 115 L171 139 L198 137 L224 116Z','#378191')
  shape('M212 135 L170 142 L195 148 L222 137Z','#1b395c')
  rect(1505,102,31,5,'#1c2531')
  rect(1505,107,31,5,'#bf4333')
  rect(1505,112,31,5,'#e0ad46')
  for(let i=0;i<6;i++)rect(1400+i*12,166,9,12,'#475062')
  for(let i=0;i<23;i++)rect(307+i*53.5,160,20,1.8,'#cacaca')
  // Terminal glass. The far side of the concourse is visible between
  // reflections of the horizon and rows of overhead fixtures.
  const tw=2048
  rect(0,352,tw,316,'#303d4a')
  for(let i=0;i<44;i++){
    const x=i*47
    rect(x+1,566,46,99,shade(566,99,'#1d2732','#455467','#4c5664'))
    if(i%4){
      rect(x+2,584,45,76,shade(584,76,'#182431','#3d495b'))
      for(let j=0;j<12;j++)rect(x+3,589+j*6,42,.95,'#212b38')
      rect(x+5,605,38,7,'#1b2431')
    }else{
      rect(x+13,599,17,60,'#25323e')
      rect(x+16,605,11,17,'#5d7684')
      rect(x+1,574,45,3,'#fce5b3')
    }
    rect(x+1,582,2.4,81,'#7b8490')
    rect(x,635,4,25,'#d19435')
    rect(x,646,4,4,'#272730')
  }
  for(const v of [366,462]){
    rect(0,v,tw,96,shade(v,96,'#1b2941','#607486','#3b505e','#253645'))
    let brightness=0
    for(let i=0;i<99;i++){
      const x=20.72*i
      if(i%4===0)brightness=random()
      const lit=brightness>.22
      g.globalAlpha=.44+.52*random()
      if(lit){
        rect(x,v,21,89,shade(v,89,'#322c2e','#b68d5e','#f5d399','#736250','#494042'))
        rect(x,v+10,21,3.8,'#967854')
        rect(x+2,v+23,16,1.8,'#fff3c9')
        rect(x-3,v+29,20,1.3,'#fffbd9')
        rect(x+9,v+39,19,1.6,'#fff1c1')
        if(i%3===0)rect(x+3,v+17,3.7,64,'#3a3b44')
        if(i%6===0){
          rect(x+6,v+27,15,22,'#1f323e')
          for(let l=0;l<4;l++)rect(x+8,v+30+4*l,11,1,'#7794a1')
        }
        // Furniture, figures and luggage visible in silhouette.
        for(let l=0;l<3;l++){
          const a=x+random()*17,h=4+random()*9
          rect(a,v+74-h,4,h,'#33313a')
          if(h>9)rect(a+1,v+70-h,2.5,4,'#3c3432')
        }
      }
      g.globalAlpha=.21+.37*random()
      rect(x,v,21,94,shade(v,94,'#1d2c44','#637e97','#bdc8cf','#233850','#253045'))
      g.globalAlpha=1
      rect(x,v,1.6,94,'#273b50')
      rect(x+1.6,v,.9,94,'#a2acb0')
    }
    for(const d of [7,49,78,89]){
      rect(0,v+d,tw,2.9,'#263847')
      rect(0,v+d+2.9,tw,.96,'#adb4b5')
    }
  }
  // Two curved strokes painted directly on the swept fin.
  rect(0,672,312,142,'#142d52')
  g.save()
  g.translate(0,672)
  shape('M11 96 Q163 85 295 6 Q201 101 11 96','#e9eded')
  shape('M33 105 Q167 107 249 57 Q185 118 33 105','#5db3c7')
  shape('M301 0 L254 142 L250 142 L298 0Z','#0a1e34')
  g.restore()
  rect(0,792,307,3,'#12253e')
  // Nacelle inspection doors and belly service panel.
  rect(316,672,260,142,'#e8ecec')
  for(const x of [344,427,483,543]){
    rect(x,672,2,142,'#a0a9b0')
    for(let j=0;j<3;j++)rect(x-4,685+46*j,9,4,'#606c78')
  }
  rect(347,757,72,17,'#bdc9ce')
  rect(351,759,68,13,'#d7dcde')
  rect(496,731,30,7,'#b66f4c')
  // Containers. Latches, battens and the buckled hem of a canvas door.
  rect(580,672,320,142,'#b8bdbe')
  for(let i=0;i<2;i++){
    const x=583+159*i
    rect(x+1,676,153,129,'#1c2833')
    for(let j=0;j<15;j++){
      const r=random()*15+49-i*13
      rect(x+3+j*10,681,10.3,119,'rgb('+r+','+(r+12)+','+(r+28)+')')
    }
    for(let j=0;j<3;j++){
      const u=x+21+54*j
      rect(u,676,4,127,'#192231')
      rect(u+4,676,1.5,127,'#76828a')
      rect(u-2,775,8,13,'#afac92')
    }
    rect(x,799,155,6,'#c6872c')
    rect(x+31,692,30,15,'#bbbcb0')
    type(x+33,704,'0'+(51+i),12,'#313b47')
  }
  for(let i=0;i<4;i++){
    const x=904+122*i
    rect(x,675,120,128,'#1c2c42')
    type(x+9,765,String(41+i),91,'#ffcb71')
  }
  // Dark reflective glazing and rubber seals of the ramp bus.
  rect(1396,675,646,132,shade(675,132,'#283446','#647784','#1c3249','#243546'))
  for(let j=0;j<12;j++){
    const x=1396+53.85*j
    rect(x,675,4,132,'#142330')
    rect(x+1,775,52,29,'#142330')
    rect(x+9,747,27,42,'#263440')
    rect(x+12,747,24,3,'#505360')
    if(j%3===0)rect(x+4,691,47,3,'#e4c69c')
  }
  // Reflections of the sky, headrests, pillars and dashboard in truck cabs.
  rect(0,815,2048,33,'#202a35')
  for(const x of [3,168]){
    rect(x,815,161,33,shade(815,33,'#253950','#8da4bc','#a3a8a5','#33485c','#212a36'))
    g.globalAlpha=.72
    for(const i of [14,95]){
      rect(x+i,835,35,13,'#172431')
      rect(x+i+7,828,21,9,'#233241')
    }
    rect(x+8,819,144,1.3,'#f8deb4')
    rect(x+27,817,51,2,'#192a38')
    rect(x+5,843,152,5,'#132431')
    g.globalAlpha=1
  }
  for(const i of [0,1]){
    const x=336+i*91
    rect(x,815,89,33,'#151921')
    rect(x+1.5,817,86,29,'#e19724')
    type(x+10,841,i?'A3':'B8',29,'#1c2431')
    rect(x+57,830,22,3,'#1a2834')
    for(let j=0;j<7;j++){
      rect(x+(i?77-j:57+j),830-j,3,2,'#1a2834')
      rect(x+(i?77-j:57+j),831+j,3,2,'#1a2834')
    }
  }
  rect(524,816,93,30,'#dc9f37')
  type(528,840,'JET A1',24,'#242932')
  rect(624,816,144,30,'#dcd9ce')
  type(630,840,'31 • 224',29,'#1e2b37')
  rect(774,816,160,29,'#242e3a')
  for(let i=0;i<4;i++)rect(774,818+i*7,160,2,'#708090')
  rect(845,819,18,24,'#adbac2')
  rect(850,822,8,17,'#41474a')
  // Continuous, mip-filtered skyline. A cut-out treetop fringe replaces
  // subpixel triangles that used to shimmer against the sky during pans.
  const tau=Math.PI*2
  for(let i=0;i<3;i++){
    const y=[887,921,953][i]
    const colour=shade(y-18,55,...[['#a1a1b0','#c8c0bb'],['#7c8294','#b2a7a4'],['#465461','#606866']][i])
    for(let j=0;j<tw;j++){
      const t=j*tau/tw+3.1*i
      const h=y+11*Math.sin(6*t)+8*Math.cos(9*t)+4*Math.cos(24*t)+2*Math.cos(59*t)+random()*1.8+1.1*Math.sin(t*143)
      rect(j,h,1,1024-h,colour)
      rect(j,h+1,1,random()*7,'#f2cfa609')
      if(i===2&&j%2===0){
        const r=random()*7+3
        g.fillStyle=j%3?'#3e4c54':'#42515c'
        g.beginPath()
        g.ellipse(j,h-2,1.5+random()*4,r,0,0,tau)
        g.fill()
      }
    }
  }
  for(let i=0;i<2700;i++){
    const x=random()*2048,y=947+random()*72
    rect(x,y,random()*4,random()*2,random()>.5?'#b4b5a712':'#2e39411d')
  }
  const texture=new T.CanvasTexture(c)
  texture.colorSpace=T.SRGBColorSpace
  texture.flipY=false
  texture.anisotropy=4
  return texture
}
