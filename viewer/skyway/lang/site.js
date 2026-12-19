import {de, lang, localize, setCatalogue, t} from './core.js'

const labels = new Map([
  ['Boarding pass','Bordkarte'],
  ['Launch trailer','Trailer'], ['Behind the build','So entstand der A380'],
  ['Explore','Entdecken'], ['Inside','Kabine'], ['Engineering','Technik'], ['Library','Mediathek'],
  ['Home','Startseite'], ['Share view','Ansicht teilen'], ['Full screen','Vollbild'],
  ['Exit full screen','Vollbild verlassen'], ['Search','Suchen'], ['Close','Schließen'],
  ['Browse views','Ansichten durchsuchen'], ['Browse','Übersicht'], ['Show more','Mehr anzeigen'],
  ['Find a view, seat or part','Ansicht, Sitz oder Bauteil suchen'],
  ['Searching…','Suche läuft…'], ['No matching seats, views or parts.','Keine passenden Sitze, Ansichten oder Bauteile gefunden.'],
  ['Search is unavailable. Try again.','Suche nicht verfügbar. Versuch es noch einmal.'],
  ['Flight','Flug'], ['Cutaway','Schnitt'], ['Assembly','Einzelteile'], ['Full model','Gesamtmodell'],
  ['Window','Fenster'], ['Cloud break','Wolkenflug'], ['Polar night','Polarnacht'],
  ['Alpenglow','Alpenglühen'], ['Sunshower','Sonnenregen'], ['Total eclipse','Sonnenfinsternis'],
  ['Eclipse','Finsternis'], ['Eclipse phase','Phase der Sonnenfinsternis'],
  ['Play eclipse','Sonnenfinsternis abspielen'], ['Pause eclipse','Sonnenfinsternis anhalten'],
  ['Replay eclipse','Sonnenfinsternis wiederholen'],
  ['Sky','Himmel'], ['Sunrise','Sonnenaufgang'], ['Day','Tag'], ['Sunset','Sonnenuntergang'],
  ['Night','Nacht'], ['Thunderstorm','Gewitter'], ['Time of day','Tageszeit'],
  ['Turn on storm sound','Gewitterton einschalten'], ['Mute storm','Gewitter stummschalten'],
  ['Now','Jetzt'], ['Use local time','Ortszeit übernehmen'], ['Original sky','Ursprünglicher Himmel'],
  ['Loading sky','Himmel wird geladen'], ['Sky unavailable. Retry','Himmel erneut laden'],
  ['Play a day','Tagesverlauf abspielen'], ['Pause the day','Tagesverlauf anhalten'],
  ['Flight deck','Cockpit'], ['Cabin walk','Kabinenrundgang'], ['Open engine','Offenes Triebwerk'],
  ['Start engines','Triebwerke starten'], ['Interactive cockpit','Interaktives Cockpit'],
  ['Cross sections','Querschnitte'], ['Seat map','Sitzplan'], ['Annotated cutaway','Schnittbild mit Details'],
  ['Departure','Start'], ['Replay intro','Intro wiederholen'], ['360° views','360°-Ansichten'],
  ['Window seat','Fensterplatz'], ['Lights out','Nachtruhe'], ['Main deck','Hauptdeck'],
  ['Upper deck','Oberdeck'], ['Forward stairs','Vordere Treppe'], ['Rear stairs','Hintere Treppe'],
  ['Galley','Bordküche'], ['Washroom','Waschraum'], ['Crew rest','Ruheraum der Crew'],
  ['Cargo hold','Frachtraum'], ['Open panels','Offene Wartungsklappen'], ['Moving parts','Bewegliche Teile'],
  ['Forward hold','Vorderer Frachtraum'], ['Aft hold','Hinterer Frachtraum'], ['Baggage','Gepäck'],
  ['Three shafts','Drei Wellen'], ['Landing gear','Fahrwerk'], ['Airframe','Flugzeugzelle'],
  ['Wing','Tragfläche'], ['Wing box','Flügelkasten'], ['Avionics','Avionik'], ['Tail bay','Heckraum'],
  ['Empennage','Leitwerk'], ['Cabin systems','Kabinentechnik'], ['Cooling','Kühlung'], ['Climb','Steigflug'],
  ['Flight controls','Flugsteuerung'], ['Engines','Triebwerke'], ['Gallery','Galerie'], ['Films','Filme'],
  ['Drawings','Zeichnungen'], ['Deck plans','Deckpläne'], ['Panoramas','Panoramen'], ['About','Über das Projekt'],
  ['Nose gear','Bugfahrwerk'], ['Vertical tail','Seitenleitwerk'], ['Weather radar','Wetterradar'],
  ['Crew berth','Crew-Koje'], ['Auxiliary power','Hilfstriebwerk'], ['Engine pylon','Triebwerkspylon'],
  ['Inside the wing','Im Flügel'], ['Tailplane','Höhenleitwerk'], ['In flight','Im Flug'],
  ['Introduction','Intro'], ['Side elevation','Seitenansicht'], ['Plan view','Draufsicht'],
  ['Stations','Stationen'], ['Front elevation','Vorderansicht'], ['Aircraft','Flugzeug'],
  ['Explore the A380','Den A380 entdecken'], ['Airbus A380 in flight','Airbus A380 im Flug'],
  ['Menu','Menü'], ['Pause flight','Flug anhalten'], ['Resume flight','Flug fortsetzen'],
  ['View A380 Atlas on GitHub (opens in a new tab)','A380 Atlas auf GitHub ansehen (öffnet einen neuen Tab)'],
  ['View on GitHub','Auf GitHub ansehen'], ['Return home','Zur Startseite'], ['Back','Zurück'],
  ['Skip intro','Intro überspringen'], ['Skip','Überspringen'], ['Pause intro','Intro anhalten'],
  ['Turn on sound','Ton einschalten'], ['Mute intro','Ton ausschalten'],
  ['Resume intro','Intro fortsetzen'], ['Play','Abspielen'], ['Intro position','Position im Intro'],
  ['Separate the aircraft','Flugzeug zerlegen'], ['Aircraft view','Flugzeugansicht'], ['Go inside','Einsteigen'],
  ['Reset view','Ansicht zurücksetzen'], ['Reveal the cabin','Kabine freilegen'], ['Loading','Wird geladen'],
  ['Loading the aircraft','Flugzeug wird geladen'], ['Try again','Erneut versuchen'], ['Open gallery','Galerie öffnen'],
  ['Drag to orbit. Zoom with two fingers or scroll. Select a part to look closer.',
    'Zum Drehen ziehen. Mit zwei Fingern oder dem Mausrad zoomen. Für Details ein Bauteil auswählen.'],
  ['Drag to look around. Zoom with two fingers or scroll to lean closer.',
    'Zum Umsehen ziehen. Mit zwei Fingern oder dem Mausrad näher ans Fenster rücken.'],
  ['Link copied','Link kopiert'], ['Copy link','Link kopieren'], ['Full screen unavailable','Vollbild nicht verfügbar'],
  ['3D is unavailable','3D ist nicht verfügbar'], ['This view didn’t load','Die Ansicht konnte nicht geladen werden'],
  ['Try a browser with WebGL 2, or visit the gallery.','Nutze einen Browser mit WebGL 2 oder öffne die Galerie.'],
  ['Open this web edition from an HTTP or HTTPS address.','Öffne diese Webversion über eine HTTP- oder HTTPS-Adresse.'],
  ['Check your connection or choose another view.','Prüfe deine Verbindung oder wähle eine andere Ansicht.'],
  ['Back to flight','Zurück zum Flug'], ['Detailed A380 model','A380 im Detail']
])

export const german = text => labels.get(text) ?? text
export const site = text => de ? labels.get(text) ?? t(text) : text

let catalogue
export function loadCatalogue() {
  return catalogue ??= import('./catalogue.js').then(({germanLabel}) => {
    setCatalogue(germanLabel)
    return germanLabel
  }).catch(error => {
    catalogue = null
    throw error
  })
}

export function mountLanguage() {
  // Closing a restored menu returns to the preceding history entry, which
  // can still carry the language of the original shared URL.
  if (history.state?.switched) addEventListener('popstate', () => {
    const url = new URL(location.href)
    if (url.searchParams.get('lang') !== lang) {
      url.searchParams.set('lang', lang)
      history.replaceState(history.state, '', url)
    }
  })
  for (const id of ['world','controls','notice','gate','buffer','snack','directory'])
    localize(document.getElementById(id), german)
  if (de) {
    document.querySelector('meta[name=description]').content =
      'Entdecke den Airbus A380 im Flug. Zerlege das 3D-Modell, besuche das Cockpit und nimm auf einem der beiden Passagierdecks Platz.'
    document.querySelector('meta[property="og:title"]').content = 'A380 · Im Flug'
    document.querySelector('meta[property="og:description"]').content = 'Von den Wolken ins Cockpit. Entdecke den A380 in 3D.'
  }
}

export function switchLanguage(next, shelf) {
  if (next === lang) return
  const url = new URL(location.href)
  try { localStorage.setItem('a380.language', next) } catch {}
  url.searchParams.set('lang', next)
  history.replaceState({...history.state, shelf, switched:true}, '', url)
  location.reload()
}
