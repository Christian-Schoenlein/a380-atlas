import {tile} from './airfield-mesh.js'

const white=0xe6e5dc,coal=0x202732,metal=0xaeb8be,blue=0x2a4665
const amber=0xff9525,slate=0x3e4a55
const cloth=[tile(585,677,736,804),tile(744,677,895,804)]
const glass=tile(1399,679,2039,801)
const pane=tile(4,815,159,847)

// UV panels sit on open frames rather than being offset from an existing
// wall by a few millimetres. This matters at the cockpit's 6 mm near clip.
function cabin(m,x,y,z,w,l,h){
  const {box,quad}=m
  const side=w*.5,end=l*.5
  const a=[x+side,y+end,z],b=[x-side,y+end,z]
  const c=[x-side,y-end,z],d=[x+side,y-end,z]
  const top=([x,y])=>[x,y-.16*Number(y===a[1]),z+h]
  for(const [p,q] of [[a,b],[b,c],[c,d],[d,a]]){
    quad(p,q,top(q),top(p),0xc7d7e3,.91,1,pane,.7)
    m.rod(p,top(p),.122,white)
  }
  box(x,y-.07,z+h,w+.17,l+.06,.117,white)
  for(const s of [-1,1]){
    const i=x+s*(side+.12)
    m.rod([i,y+end-.12,z+h-.1],[i+s*.15,y+end-.16,z+h-.21],.046,coal)
    box(i+s*.12,y+end-.16,z+h*.55,.121,.137,.289,coal)
    box(i+s*.12,y+end-.16,z+h*.55+.1,.129,.143,.031,metal)
    box(x+s*(side+.03),y-end+.24,z+.013,.044,.18,.08,coal)
  }
  m.rod([x+side-.17,y+end+.045,z],[x-.17,y+end-.075,z+h*.76],.045,coal)
  m.rod([x-side+.17,y+end+.045,z],[x-side+.52,y+end-.075,z+h*.65],.033,coal)
}

export function carts(m,x,y,n=3){
  const {box,quad,wheels,rod}=m
  for(let i=0;i<n;i++){
    const a=y-i*2.83
    for(const s of [-1,1])wheels(x,a+s*.72,.218,1.48)
    box(x,a,.36,1.56,2.51,.18,0x252731)
    for(const s of [-1,1]){
      rod([x+s*.5,a+.97,.4],[x,a+1.67,.33],.073,metal)
      box(x+.745,a+s*1.11,.41,.105,.15,.076,amber)
    }
    const u=x+.751,b=a-1.11,c=a+1.11
    box(x-.056,a,.54,1.38,2.21,1.34,0xb7bdc2)
    quad([u,b,.53],[u,c,.53],[u,c,1.88],[u,b,1.88],white,1.1,.71,cloth[i%2])
    for(const v of [b,c]){
      box(x+.709,v,.529,.167,.044,1.35,0x969fa5)
      box(x,v,.51,1.53,.042,.08,slate)
      for(const j of [-.5,.5])box(x+j,v,.71,.041,.046,1.06,metal)
    }
    box(x,a,1.88,1.54,2.29,.061,0xcacac2)
    box(x+.79,a,.48,.055,2.17,.071,0xe29d3d)
  }
}

export function shuttle(m,x,y){
  const {box,wheels,quad}=m
  for(const a of [-3.88,4.2])wheels(x,y+a,.49,2.79)
  box(x,y,.44,2.68,12.41,.84,0xbdc8cb)
  box(x,y,.41,2.69,12.31,.16,coal)
  box(x,y,1.28,2.45,12.43,1.58,0x263953)
  box(x,y,2.86,2.76,12.48,.24,0xb7c4c9)
  box(x,y-2.8,3.10,1.93,3.1,.26,0x939fa1)
  box(x,y,.91,2.76,12.52,.25,0x294a84)
  const u=x+1.351,b=y-6.18,c=y+6.18
  quad([u,b,1.28],[u,c,1.28],[u,c,2.86],[u,b,2.86],0xa6b8ca,1,1,glass,.84)
  for(const h of [-5.47,0,5.47]){
    box(x+1.39,y+h,.37,.11,1.18,2.65,0x172b3b)
    box(x+1.47,y+h,.4,.05,.058,2.57,0x919ba7)
    box(x+1.49,y+h,2.73,.038,.99,.072,0xe3af47)
    box(x+1.47,y+h,.38,.07,1.17,.13,0x38445a)
  }
  for(const s of [-1,1]){
    box(x+s*1.07,y-6.25,.77,.27,.12,.17,0xffd695,2.84)
    box(x+s*1.43,y-6.13,2.21,.2,.17,.37,0x152436)
    box(x+s*.88,y+6.22,.58,.21,.17,.32,0xc1371d)
  }
  box(x,y-6.238,2.47,2,.074,.34,coal)
  for(let i=-5;i<=5;i++)box(x+i*.108,y-6.3,2.61,.062,.032,.085,amber,2)
  for(let i=0;i<5;i++)box(u+.02,b+.52,.51+i*.078,.04,.67,.031,0x424e5b)
}

export function tractor(m,x,y,n=3){
  const {box,drum,wheels}=m
  carts(m,x,y-3.18,n)
  for(const s of [-1,1])wheels(x,y+s,.357,1.69)
  box(x,y,.32,1.57,3.57,.77,0xd7d8d1)
  box(x+.81,y-.181,.592,.162,1.191,.062,metal)
  box(x,y-1.1,1.09,1.45,1.26,.15,0xc4c6c2)
  box(x,y,.293,1.54,3.64,.15,slate)
  box(x,y+.43,1.09,1.51,1.84,.12,white)
  cabin(m,x,y+.43,1.21,1.42,1.73,.937)
  for(const s of [-1,1]){
    box(x+s*.55,y+1.8,.74,.24,.085,.179,0xffe6bc,4)
    box(x+s*.55,y-1.81,.68,.26,.061,.17,0x8c1f13)
    for(const k of [-1,1]){
      box(x+s*.82,y+k,.69,.15,.91,.065,coal)
      box(x+s*.808,y+k,.917,.056,.76,.071,blue)
    }
  }
  box(x+.792,y-1.46,.75,.054,.4,.14,amber)
  box(x+.792,y+.30,.93,.068,.95,.083,blue)
  box(x+.832,y,.38,.165,.81,.083,coal)
  for(let k=0;k<4;k++){
    box(x+.818,y-.62,.73+.054*k,.038,.49,.026,slate)
    box(x,y+1.828,.568+.085*k,.696,.05,.038,coal)
  }
  drum(x,y+.12,2.264,.131,.067,.12,coal,8)
  drum(x,y+.12,2.33,.102,.141,.083,amber,8)
}

function serviceTruck(m,x,y,fuel){
  const {box,wheels,rod,quad}=m
  const length=fuel?10.3:8.2
  for(const a of fuel?[-3.61,-2.36,4.07]:[-2.85,3.22])wheels(x,y+a,.552,2.52)
  box(x,y,.45,2.31,length,.46,slate)
  const b=y+length/2-1.11
  box(x,b,.64,2.41,2.25,1.24,white)
  cabin(m,x,b,1.88,2.35,2.12,1.073)
  for(const s of [-1,1]){
    box(x+s*1.231,b,1.49,.082,2,.27,blue)
    box(x+s*.926,b+1.133,.843,.381,.097,.23,0xffd390,3.04)
    box(x+s*.926,b+1.133,1.11,.381,.097,.101,amber)
    box(x+s*1.21,y,.751,.12,3.4,.16,metal)
    box(x+s*.94,y+1.04,.71,.35,1.84,.627,0x627181)
  }
  const grille=b+1.197
  quad([x-1.04,grille,.91],[x+1.04,grille,.91],[x+1.04,grille,1.49],[x-1.04,grille,1.49],
    0xffffff,1,.91,tile(776,817,932,844))
  quad([x+.31,grille,.617],[x-.31,grille,.617],[x-.31,grille,.774],[x+.31,grille,.774],
    0xffffff,1,1,tile(625,817,767,844))
  box(x,b+1.11,.407,2.489,.184,.174,metal)
  box(x,b+1.14,.596,2.456,.061,.061,coal)
  for(const s of [-1,1]){
    box(x+s*1.215,b-.6,1.327,.071,.203,.1,slate)
    box(x+s*1.257,b-.592,.532,.151,.432,.073,slate)
    box(x+s*1.214,b-.683,1.091,.066,.059,.76,metal)
    box(x+s*1.311,b-.824,.65,.14,.56,.05,metal)
    box(x+s*.659,b+.093,3.083,.073,1.64,.065,0x939b9f)
  }
  m.drum(x+.71,b,3.083,.112,.169,.12,amber,8)
  if(fuel){
    // Wrapped, striped tank with end domes, service platform and hoses.
    const half=3.63,z=2.15,v=y-1.31
    for(let i=0;i<32;i++){
      const edge=(t,f,r)=>[x+Math.cos(Math.PI*t/16)*r,v+f,z+Math.sin(Math.PI*t/16)*r]
      const normal=t=>[Math.cos(Math.PI*t/16),0,Math.sin(Math.PI*t/16)]
      let prev
      for(const [j,[f,r]] of [[-half-.273,.01],[-half-.24,.84],[-half,1.22],[half,1.22],[half+.24,.84],[half+.273,.01]].entries()){
        const next=[edge(i,f,r),edge(i+1,f,r)]
        if(prev){
          const paint=j===3&&(i%16===0||i%16===15)?blue:0xd9d8d3
          const normals=j===3?[normal(i),normal(i+1),normal(i+1),normal(i)]:undefined
          quad(prev[0],prev[1],next[1],next[0],paint,1,1,undefined,.55,normals)
        }
        prev=next
      }
    }
    for(const s of [-1,1]){
      const a=x+s*.39
      rod([a,v-half,3.71],[a,v+half,3.71],.071,slate)
      for(let j=-2;j<=2;j++)box(a,v+j*1.74,3.15,.06,.073,.561,metal)
    }
    box(x,v,3.31,.82,7.27,.12,metal)
    for(let j=-1;j<=1;j++)m.drum(x,v+j*2.1,3.44,.285,.079,.3,slate,8)
    box(x+1.13,v,.84,.105,6.87,.153,0x67564b)
    const u=x+1.277
    quad([u,v-2.23,1.965],[u,v-1.13,1.965],[u,v-1.13,2.344],[u,v-2.23,2.344],
      0xffffff,1.23,.84,tile(526,817,614,844))
    for(const t of [-1,1]){
      const flank=v+t*3.13
      for(let j=0;j<20;j++){
        const pt=(i,d)=>[x+1.239*Math.cos(i*Math.PI/10),flank+d,z+1.239*Math.sin(i*Math.PI/10)]
        quad(pt(j,-.043),pt(j+1,-.043),pt(j+1,.043),pt(j,.043),0x6a7281)
      }
    }
    for(const s of [-1,1]){
      box(x+s*.63,v-half-.29,.632,.07,.07,2.17,slate)
      box(x+s*.81,v-half-.33,.683,.437,.076,.178,0xcc4a2d)
    }
    box(x,v-half-.34,.411,2.47,.137,.129,metal)
    box(x+.096,v-half-.33,2.11,2.132,.081,.36,blue)
    for(let j=0;j<9;j++)box(x-.131,v-half-.47,.78+.286*j,.49,.103,.057,slate)
    for(const s of [-1,1])box(x-.131+s*.22,v-half-.47,.711,.069,.077,2.49,slate)
  }else{
    // Raised catering box and the two pairs of scissor links.
    for(const s of [-.89,.89]){
      rod([x+s,y-3.69,.85],[x+s,y+1.32,2.69],.178,slate)
      rod([x+s,y+1.32,.85],[x+s,y-3.69,2.69],.178,slate)
    }
    box(x,y-1.12,2.63,2.56,5.87,2.52,white)
    box(x,y-1.12,2.66,2.62,5.91,.197,blue)
    box(x+1.297,y-1.12,3.94,.054,5.91,.423,0x435f70)
    for(const s of [-1,1])box(x+1.33,y-1.12+s*2.83,2.83,.061,.065,2.37,metal)
    box(x,y+2.35,2.71,2.37,.96,.16,slate)
    for(const s of [-1,1])box(x+s*1.17,y+2.35,2.89,.097,.96,.74,metal)
  }
}

function crew(m,x,y,side){
  const {rod,drum}=m
  for(const s of [-1,1]){
    const foot=[x+s*.143,y+s*.099,.066]
    const knee=[x+s*.103+side*.04,y+s*.108,.483]
    const ankle=[foot[0]+.019,foot[1],.21]
    rod([x+s*.055,y+s*.065,.94],knee,.207,coal,6)
    rod(knee,foot,.159,coal,6)
    rod(ankle,[ankle[0]+.004,ankle[1],.267],.169,0xaeaaa1,6)
    rod(foot,[foot[0]+side*.213,foot[1]+.029,.073],.135,0x171b23,6)
    const elbow=[x+.038,y+s*.254,1.096]
    const hand=[x+side*(s>0?.31:.083),y+s*.216,.956+s*.147]
    rod([x,y+s*.164,1.411],elbow,.146,slate,6)
    rod(elbow,hand,.128,0x41444a,6)
    drum(hand[0],hand[1],hand[2]-.054,.056,.104,.052,0x6e4937,6)
    rod([x+.081,y+s*.11,1.034],[x+.073,y+s*.147,1.412],.052,0xe5dac2)
  }
  drum(x,y,.804,.17,.148,.154,coal,8)
  drum(x,y,.931,.177,.225,.169,0xe66a0a,8)
  drum(x,y,1.156,.174,.071,.18,0xe9e8d2,7)
  drum(x,y,1.227,.18,.208,.196,0xed8815,8)
  drum(x,y,1.435,.196,.067,.094,slate,7)
  drum(x+.03,y,1.503,.098,.199,.122,0x714931,7)
  drum(x+.051*side,y,1.668,.147,.044,.136,0x9ca5a5,8)
  drum(x+.032*side,y,1.712,.136,.083,.061,0xc0c0b9,8)
  drum(x+.03,y,1.586,.13,.048,.128,0x2d353d,7)
}

export function turnaround(m,glow){
  for(const [x,y] of [[-62,11.9],[-64,25.64],[-60,-24],[-60,-30],[-69,-45],[-78,3],[-81,-6.5],
    [-56,42.59],[-31,-36],[-36,-37.4],[-34,-49],[-23,-60],[-27,40],[-24,41.6],[-21,43.2]]){
    m.box(x,y,.01,.441,.441,.043,coal)
    m.drum(x,y,.055,.175,.273,.124,0xdd4c13,6)
    m.drum(x,y,.328,.124,.151,.091,0xf4e6d3,6)
    m.drum(x,y,.479,.091,.221,.039,0xea5819,6)
  }
  for(const [x,y,s] of [[-63.7,-9.6,1],[-64.4,-9.1,1],[-64.25,12.73,-1],[-77.8,23.5,1],
                       [-30.3,-38.7,-1],[-55.5,40.5,-1],[-27.3,-62.05,-1]])
    crew(m,x,y,s)
  for(const [x,y,fuel] of [[-29,-63,true],[-22,58,true],[-77,29.4,false],[-55,-57.7,false]]){
    serviceTruck(m,x,y,fuel)
    glow(x+.71,y+(fuel?4.04:2.99),3.29,.64,amber,1)
  }
  tractor(m,-59,6.27,1)
  tractor(m,-32,45,2)
}
