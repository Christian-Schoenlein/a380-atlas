import {de, localize, lang} from '../lang/core.js'
import {takes as originals} from '../flight/choices.js'

export const takes = de ? [
  ['Original','Heck, Flügel, Triebwerke und zuletzt beide Decks.'],
  ['Impuls','Ein Impuls lässt alle Teile gleichzeitig auseinanderfliegen.'],
  ['Reißverschluss','Vom Bug bis zum Heck löst sich ein Teil nach dem anderen.'],
  ['Falter','Beide Flügel klappen gemeinsam nach oben und öffnen sich.'],
  ['Fallflug','Die vier Triebwerke tauchen ab, bevor sich die Flügel heben.'],
  ['Spirale','Die Bauteile winden sich um die Kabine.'],
  ['Seitenwind','Ein Flügel hebt ab. Eine Welle läuft zur anderen Flügelspitze.'],
  ['Buch','Die Außenhaut klappt auf und gibt beide Decks frei.'],
  ['Dreiklang','Das Flugzeug öffnet sich in drei Schritten.'],
  ['Schleuder','Die Flügel schwingen nach vorne und schnellen zurück.'],
  ['Zero G','Die Teile steigen auf, schweben und sinken unterschiedlich schnell zurück.']
] : originals

const labels = new Map([
  ['Return to the A380','Zurück zum A380'], ['Flight 5 opening','Intro von Flight 5'],
  ['Compare','Vergleichen'], ['Copy comparison link','Vergleichslink kopieren'],
  ['Copy take link','Link zur Animation kopieren'], ['Copy link','Link kopieren'],
  ['Separation preview','Vorschau der Zerlegung'], ['Loading aircraft','Flugzeug wird geladen'],
  ['Preview unavailable','Vorschau nicht verfügbar'], ['Try again','Erneut versuchen'],
  ['Watch the full intro','Ganzes Intro ansehen'], ['Full intro','Zum Intro'],
  ['Previous take','Vorherige Animation'], ['Next take','Nächste Animation'],
  ['Preview position','Position in der Vorschau'], ['Playback speed','Geschwindigkeit'],
  ['Play','Abspielen'], ['Replay','Wiederholen'], ['Opening takes','Startanimationen'],
  ['In use','Aktiv'], ['Use','Wählen'], ['Default opening','Standardanimation'],
  ['Saved in this browser','In diesem Browser gespeichert'], ['Save as this browser’s opening','Als Startanimation speichern'],
  ['Storage is off. Open Full intro to use this take.','Speichern ist deaktiviert. „Zum Intro“ spielt diese Animation ab.'],
  ['Comparison link copied','Vergleichslink kopiert'], ['Take link copied','Link zur Animation kopiert']
])
function translate(text) {
  return labels.get(text) ?? text
    .replace(/^Watch the full intro with (.+)$/, 'Ganzes Intro mit „$1“ ansehen')
    .replace(/^Use (\d+)$/, 'Wählen $1')
    .replace(/^(.+) is your opening$/, '„$1“ ist deine Startanimation')
    .replace(/^Use (.+) as your opening$/, '„$1“ als Startanimation wählen')
    .replace(/^Select (.+) for editing$/, '„$1“ zum Bearbeiten auswählen')
    .replace(/^(.+) will play when you explore on this browser\.$/, 'In diesem Browser startet das Intro jetzt mit „$1“.')
    .replace(/^Playback speed (.+)$/, (_,n) => 'Geschwindigkeit '+n.replace('.',','))
}

export function link(take, tour=false) {
  const url = new URL('./', location.href)
  if (new URLSearchParams(location.search).has('lang')) url.searchParams.set('lang',lang)
  if (take !== undefined) url.searchParams.set('take',take)
  if (tour) url.hash = 'tour'
  return './'+url.search+url.hash
}
localize(document.body, translate)
