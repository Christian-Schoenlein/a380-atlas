import {icon} from './symbols.js'

export function mountAbout(host){
  const root=document.createElement('article')
  root.className='about'
  root.innerHTML=`<div><h1>A380</h1>
    <p>A digital reconstruction of Lufthansa’s D-AIMK, an Airbus A380-841 with 509 passenger seats on two decks.</p>
    <p>The aircraft was built in Blender from public drawings, seating plans and photographs. The opening flight runs live in Three.js. Each cross section comes from the same model.</p>
    <p>This independent project is unaffiliated with Airbus, Lufthansa, Star Alliance and Rolls-Royce. Their names and marks identify the aircraft and its equipment. Some internal details and movements are approximate.</p>
    <div class="sources"></div>
  </div>`
  for(const [name,path] of [['Illustrated atlas','pdf/A380 Atlas.pdf?v=model-edges'],['Cutaway poster','pdf/A380 Cutaway.pdf'],['References','References.txt'],['Software credits','Notices.txt']]){
    const a=document.createElement('a')
    a.href=path;a.target='_blank';a.rel='noopener'
    a.innerHTML=name+icon('open')
    root.querySelector('.sources').append(a)
  }
  root.firstElementChild.append(document.querySelector('body > .legal').cloneNode(true))
  host.append(root)
  return {dispose:()=>root.remove(),setView(){}}
}
