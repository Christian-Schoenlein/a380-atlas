// The same edge table drives the ground mesh and the foundations. Rows
// are fixed for the duration of a flight, including while orbiting.
export function gridLayout(bearing,count){
  const c=Math.cos(bearing),s=Math.sin(bearing)
  function rows(center,wide){
    const stops=[-28,-21,-16]
    for(let n=-10;n<10;n++){
      const left=n*1.25
      stops.push(left)
      if(Math.abs(left+.625-center)<3.5)stops.push(left+.625)
    }
    stops.push(12.5,16,21,28)
    if(wide)return [-54,-43,-35,...stops,35,43,54]
    return stops
  }
  const xs=rows(7*c-10*s,false),ys=rows(-7*s-10*c,true)

  // Match chartIndex and surfaceLevel, including their half-texel origin.
  function index(p){
    return 832+Math.sign(p)*(Math.min(14,Math.abs(p))*40+Math.max(0,Math.abs(p)-14)/.15)
  }
  function at(pixels,i){
    return 32*pixels[i]+.125*pixels[i+1]+27*(pixels[i+3]/255-.45)
  }
  function height(pixels,x,y){
    const u=index(c*x-s*y),v=index(-s*x-c*y)
    const a=Math.floor(u),b=Math.floor(v)
    const i=4*(a+b*1664),j=i+4*1664
    const l=at(pixels,i)*(a+1-u)+at(pixels,i+4)*(u-a)
    const r=at(pixels,j)*(a+1-u)+at(pixels,j+4)*(u-a)
    return l*(b+1-v)+r*(v-b)
  }
  function bounds(t,rows,axis){
    let i=1
    while(rows[i]<t)i++
    const left=rows[i-1],step=(rows[i]-left)/count
    const k=Math.min(count-1,Math.floor((t-left)/step))
    axis[0]=left+k*step
    axis[1]=step
  }

  // PlaneGeometry splits every rectangle from its lower left to its
  // upper right. Use that exact triangle, not the height of the finer
  // DEM directly under the building. Return altitude in m and both
  // components of its slope for the shadow and downhill walls.
  const xCell=[0,0],yCell=[0,0]
  function fit(pixels,lots,floors){
    for(let i=0,j=0;i<lots.length;i+=4,j+=3){
      const east=lots[i]*.001+7,north=lots[i+1]*.001-10
      const x=c*east+s*north,y=c*north-s*east
      bounds(x,xs,xCell)
      bounds(y,ys,yCell)
      const x0=xCell[0],y0=yCell[0],dx=xCell[1],dy=yCell[1]
      const u=(x-x0)/dx,v=(y-y0)/dy
      const a=height(pixels,x0,y0),b=height(pixels,x0+dx,y0+dy)
      const h=u>v?height(pixels,x0+dx,y0):height(pixels,x0,y0+dy)
      const du=u>v?h-a:b-h,dv=u>v?b-h:h-a
      floors[j]=a+u*du+v*dv
      floors[j+1]=.001*(c*du/dx-s*dv/dy)
      floors[j+2]=.001*(s*du/dx+c*dv/dy)
    }
  }
  return {xs,ys,fit}
}
