// The exporter emits decimal fractions, including submillimetre hinge
// motion. Integer residuals can exceed 32 bits. Avoid bitwise truncation.
export function readTracks(bytes){
  let offset=0
  function read(){
    let b=bytes[offset++],value=b&127,scale=128
    while(b>=128){
      b=bytes[offset++]
      value+=scale*(b&127)
      scale*=128
    }
    return value
  }
  const count=read(),scale=read()
  const tracks=[]
  for(let n=0;n<count;n++){
    const length=read(),width=read()
    if(!width||length>bytes.length)throw Error('Invalid motion track')
    const values=new Float64Array(length)
    for(let i=0;i<width;i++){
      let last=0,slope=0
      for(let j=i;j<length;j+=width){
        const code=read()
        slope+=code%2?-(code+1)/2:code/2
        last+=slope
        values[j]=last/scale
      }
    }
    tracks.push(values)
  }
  if(offset!==bytes.length)throw Error('Truncated or incomplete motion tracks')
  return tracks
}
