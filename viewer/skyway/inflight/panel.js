// Artwork, button labels and local program catalogue for the seat terminal.
import {duration as exploreTime} from '../flight/itinerary.js'
export const languages={en:'English',de:'Deutsch',fr:'Français',it:'Italiano',es:'Español'}
const labels={
  home:'Home|Start|Accueil|Inizio|Inicio',
  info:'Flight info|Fluginfo|Vol|Volo|Vuelo',
  language:'Language|Sprache|Langue|Lingua|Idioma',
  off:'Off|Aus|Éteindre|Spegni|Apagar',
  seat:'Back to seat|Zum Sitz|Retour au siège|Al posto|Al asiento',
  close:'Close|Schließen|Fermer|Chiudi|Cerrar',
  back:'Back|Zurück|Retour|Indietro|Atrás',
  movies:'Movies|Filme|Films|Film|Películas',
  music:'Music|Musik|Musique|Musica|Música',
  camera:'Cameras|Kameras|Caméras|Telecamere|Cámaras',
  map:'Flight map|Flugkarte|Carte du vol|Mappa di volo|Mapa del vuelo',
  tail:'Tail|Heck|Dérive|Coda|Cola',
  forward:'Forward|Vorne|Avant|Avanti|Frontal',
  down:'Below|Unten|Dessous|Sotto|Inferior',
  myMusic:'My Music|Meine Musik|Ma musique|La mia musica|Mi música',
  myVideos:'My Videos|Meine Videos|Mes vidéos|I miei video|Mis vídeos',
  clock:'Local time|Ortszeit|Heure locale|Ora locale|Hora local',
  brightness:'Brightness|Helligkeit|Luminosité|Luminosità|Brillo',
  volume:'Volume|Lautstärke|Volume|Volume|Volumen',
  next:'Next|Weiter|Suivant|Avanti|Siguiente',
  prev:'Previous|Zurück|Précédent|Precedente|Anterior',
  play:'Play|Abspielen|Lecture|Riproduci|Reproducir',
  pause:'Pause|Pause|Pause|Pausa|Pausa',
  list:'Now playing|Wiedergabe|En cours|In riproduzione|En reproducción',
  full:'Full screen|Vollbild|Plein écran|Schermo intero|Pantalla completa',
  exit:'Exit full screen|Vollbild beenden|Quitter le plein écran|Riduci|Salir de pantalla completa',
  seek:'Playback position|Wiedergabeposition|Position de lecture|Posizione|Posición',
  genre:'Category|Kategorie|Catégorie|Categoria|Categoría',
  all:'All|Alle|Tous|Tutti|Todas',
  outside:'In flight|In der Luft|En vol|In volo|En vuelo',
  inside:'On board|An Bord|À bord|A bordo|A bordo',
  machines:'Engineering|Technik|Technique|Tecnica|Ingeniería',
  length:'Duration|Dauer|Durée|Durata|Duración',
  title:'Title|Titel|Titre|Titolo|Título',
  order:'Sort by|Sortieren|Trier par|Ordina|Ordenar',
  featured:'Featured|Auswahl|Sélection|In primo piano|Destacados',
  flight:'The A380|Der A380|L’A380|L’A380|El A380',
  walk:'Cabin walk|Kabinenrundgang|Visite de la cabine|Visita della cabina|Visita a la cabina',
  motion:'In motion|In Bewegung|En mouvement|In movimento|En movimiento',
  assembly:'Assembly|Montage|Assemblage|Montaggio|Montaje',
  departure:'Departure|Abflug|Décollage|Decollo|Despegue',
  remaining:'Time left|Restflugzeit|Temps restant|Tempo residuo|Tiempo restante',
  arrival:'Arrival|Ankunft|Arrivée|Arrivo|Llegada',
  city:'Munich|München|Munich|Monaco di Baviera|Múnich',
  error:'Unavailable|Nicht verfügbar|Indisponible|Non disponibile|No disponible',
  retry:'Retry|Erneut versuchen|Réessayer|Riprova|Reintentar',
  loading:'Loading|Wird geladen|Chargement|Caricamento|Cargando',
  duck:'First Class Terminal · 20 years|First Class Terminal · 20 Jahre|First Class Terminal · 20 ans|First Class Terminal · 20 anni|First Class Terminal · 20 años',
  duckView:'Rotate the duck|Ente drehen|Faire tourner le canard|Ruota la papera|Girar el pato',
  mins:'min|min|min|min|min'
}
export function phrases(lang){
  const i=Object.keys(languages).indexOf(lang)
  return k=>labels[k]?.split('|')[i]||k
}

export const line={
  home:'M2 11 12 3 22 11M5 10v11h5v-6h4v6h5V10',
  info:'M2 15 21 9Q23 8 21.7 6.7T18 6l-4 1.4L6.5 3.6 4 4.5l5.6 5-5 2L2 10l-1 .4L2 15zM4 20h17',
  language:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3c-5.5 4-5.5 14 0 18M12 3c5.5 4 5.5 14 0 18',
  off:'M12 2v10M6.4 5.6a9 9 0 1 0 11.2 0',
  back:'M20 12H4M11 5l-7 7 7 7',
  close:'M5 5l14 14m-14 0L19 5',
  prev:'M5 5v14m14 0L9 12l10-7z',
  next:'M19 5v14M5 5l10 7L5 19z',
  play:'M6 4v16l13-8z',
  pause:'M8 5v14M16 5v14',
  music:'M9 17V5l11-2v12M9 17.5c0-3.1-6-2.6-6 .9S9 20.7 9 17.5M20 15.5c0-3.1-6-2.6-6 .9s6 2.3 6-.9M9 9l11-2',
  movies:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M10 8v8l6-4z',
  list:'M4 5h.2M4 12h.2M4 19h.2M9 5h12M9 12h12M9 19h12',
  clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2',
  brightness:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5M4 20l1.5-1.5M20 4l-1.5 1.5M20 20l-1.5-1.5',
  volume:'M3 9h4l5-4v14l-5-4H3zM16 8a6 6 0 0 1 0 8M19 5a10 10 0 0 1 0 14',
  mute:'M3 9h4l5-4v14l-5-4H3zM16 9l6 6m0-6-6 6',
  arrow:'M9 5l7 7-7 7',
  down:'M5 9l7 7 7-7',
  check:'M4 12l5 5L20 6',
  full:'M3 10V4h6M3 14v6h6M21 10V4h-6m6 10v6h-6',
  exit:'M9 3v6H3m6 12v-6H3M15 3v6h6m-6 12v-6h6'
}
export const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(k==='pause'?4:1.75)+'" stroke-linecap="round" stroke-linejoin="round"><path d="'+line[k]+'"/></svg>'
// The graphic on the cabin's original welcome illustration.
export const cranePath='M-92-19 -63-14 -56-10 -23-4 -4-2 7-11 17-27 47-27 81-22 77-17 40-20 29-19 26-15 59-15 74-12 70-8 23-10 21-6 65-4 62 0 18-1 15 3 58 5 54 10 25 9 20 13 37 23 24 25 6 21 -11 14 -27 4 -60-7 -73-10Z'
export const crane='<svg viewBox="-104 -104 208 208" aria-hidden="true"><circle r="97" stroke="currentColor" fill="none" stroke-width="7"/><path fill="currentColor" d="'+cranePath+'"/></svg>'

export const movies=[
  ['flight',Math.round(exploreTime*30)/30,'outside','25-21'],['assembly',16,'machines','45-01'],
  ['walk',95.875,'inside','01-43'],['departure',24,'outside','50-01'],['motion',55,'machines','50-10']
].map(([id,duration,category,poster])=>({id,duration,category,poster:'cinema/thumb/'+poster+'.webp',file:'entertainment/'+id+'.mp4',video:true}))
export const music=[
  ['Cabin Lights','01',107.034],['Over Labrador','02',110.882],['Final Approach','03',118.2]
].map(([id,track,duration],i)=>({id,track,duration,poster:'entertainment/cover-'+(i+1)+'.webp',file:'entertainment/track-'+(i+1)+'.m4a'}))
export const catalog=[...movies,...music]
export const pad=n=>String(n).padStart(2,'0')
export const clock=t=>pad(Math.floor((t+86400)%86400/3600))+':'+pad(Math.floor((t+86400)/60)%60)
export const timecode=t=>Math.floor(t/60)+':'+pad(Math.floor(t%60))
export function remaining(seconds,label){
  const m=Math.ceil(seconds/60)
  return Math.floor(m/60)+' h '+pad(m%60)+' '+label
}
