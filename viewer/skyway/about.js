import {de,lang} from './lang/core.js'
import {icon} from './symbols.js'

export function mountAbout(host){
  const root=document.createElement('article')
  root.className='about'
  root.innerHTML=`<div><h1>A380</h1>
    ${de?`<p>Eine digitale Rekonstruktion der D-AIMK von Lufthansa, eines Airbus A380-841 mit 509 Passagiersitzen auf zwei Decks.</p>
    <p>Das Modell entstand in Blender anhand öffentlich zugänglicher Zeichnungen, Sitzpläne und Fotos. Three.js berechnet den Flug zu Beginn in Echtzeit. Alle Querschnitte stammen aus demselben Modell.</p>
    <p>Dieses unabhängige Projekt entstand ohne Auftrag oder Unterstützung von Airbus, Lufthansa, Star Alliance oder Rolls-Royce. Die Namen und Marken dienen der Darstellung des Flugzeugs und seiner Ausrüstung. Einige Details im Inneren und manche Bewegungen sind angenähert.</p>`:
    `<p>A digital reconstruction of Lufthansa’s D-AIMK, an Airbus A380-841 with 509 passenger seats on two decks.</p>
    <p>The aircraft was built in Blender from public drawings, seating plans and photographs. The opening flight runs live in Three.js. Each cross section comes from the same model.</p>
    <p>This independent project is unaffiliated with Airbus, Lufthansa, Star Alliance and Rolls-Royce. Their names and marks identify the aircraft and its equipment. Some internal details and movements are approximate.</p>`}
    <a class="build-link" href="behind-the-build.html?lang=${lang}">${de?'So entstand der A380':'Behind the build'} ${icon('next')}</a>
    <div class="sources"></div>
  </div>`
  const names=['Bildatlas (EN)','Schnittposter (EN)','Quellen (EN)','Softwarelizenzen (EN)']
  for(const [name,path] of [['Illustrated atlas','pdf/A380 Atlas.pdf?v=model-edges'],['Cutaway poster','pdf/A380 Cutaway.pdf'],['References','References.txt'],['Software credits','Notices.txt']]){
    const a=document.createElement('a')
    a.href=path;a.target='_blank';a.rel='noopener'
    a.innerHTML=(de?names.shift():name)+icon('open')
    root.querySelector('.sources').append(a)
  }
  root.firstElementChild.append(document.querySelector('body > .legal').cloneNode(true))
  host.append(root)
  return {dispose:()=>root.remove(),setView(){}}
}
