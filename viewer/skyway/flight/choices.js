// 0 is the shipping Flight 5 choreography. Keep existing links stable.
export const takes=[
  ['Original','Tail, wings, engines, then both decks.'],
  ['Burst','A single impulse sends the whole aircraft outward.'],
  ['Zipper','A release travels from the nose to the tail.'],
  ['Butterfly','Both wings fold up and open together.'],
  ['Engine drop','The four engines dive away before the wings lift.'],
  ['Helix','The layers spiral around the cabin.'],
  ['Crosswind','One wing takes off. A wave follows across the span.'],
  ['Open book','The outer shells roll back to uncover the decks.'],
  ['Three beats','The aircraft opens in three precise steps.'],
  ['Slingshot','The wings swing forward and whip back into place.'],
  ['Zero G','The parts rise, drift and settle at different speeds.']
]
export const choiceKey='a380.opening'
export const defaultTake=10 // Zero G. Keep 0 selectable as Original.
export const first=5.26,length=4.2
export function parseTake(raw){
  return /^(?:[0-9]|10)$/.test(raw)?Number(raw):null
}
export function preference(){
  try{return parseTake(localStorage.getItem(choiceKey))??defaultTake}
  catch{return defaultTake}
}
export function opening(){
  return parseTake(new URLSearchParams(location.search).get('take'))??preference()
}
