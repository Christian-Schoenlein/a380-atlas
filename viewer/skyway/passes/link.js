export const defaultSeat='71A'
export const nameLimit=48

let seats
export function roster(){
  if(!seats){
    seats=new Map()
    for(const [deck,cabin,rows] of globalThis.__A380_ROWS__){
      for(const row of rows){
        const number=parseInt(row,10)
        for(const letter of row.slice(String(number).length)){
          const id=number+letter
          seats.set(id,{id,number,letter,deck,cabin})
        }
      }
    }
  }
  return seats
}

export function passengerName(value){
  const name=value.normalize('NFC').replace(/\s/gu,' ')
    .replace(/[\p{Cc}\p{Cs}\u061c\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]/gu,'')
    .replace(/ +/g,' ').trim()
  return name.length<=nameLimit&&/[\p{L}\p{N}\p{S}\p{P}]/u.test(name)?name:''
}

export const seated=seat=>'sit/'+seat+'/25-01'
export const editor=({seat,style})=>'pass/'+seat+(style==='blueprint'?'/blueprint':'')
export const styleOf=key=>key==='blueprint'?'blueprint':'sunset'

// A compact URL-safe UTF-8 fragment fits a QR code even for non-Latin
// names. Anyone with the link can read it. Leave out query parameters.
export function passLink({name,seat,style}){
  const bytes=new TextEncoder().encode(name)
  const token=btoa(String.fromCharCode(...bytes)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'')
  return location.origin+location.pathname+'#board/'+seat+'/'+token+'/'+style
}

export function readPass(hash){
  if(!hash.startsWith('#board/'))return null
  const match=hash.length<240&&/^#board\/(\d{1,2}[A-Z])\/([\w-]+)\/(sunset|blueprint)$/.exec(hash)
  if(match&&roster().has(match[1])){
    const [,seat,token,style]=match
    try{
      const data=atob(token.replaceAll('-','+').replaceAll('_','/'))
      const value=new TextDecoder('utf-8',{fatal:true}).decode(Uint8Array.from(data,c=>c.charCodeAt(0)))
      const name=passengerName(value)
      if(name)return {name,seat,style}
    }catch{} // Malformed invitations must never select an unrelated seat.
  }
  return {invalid:true}
}
