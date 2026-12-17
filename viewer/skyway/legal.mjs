// The operator's contact details belong in deployment configuration, outside Git.
import fs from 'node:fs/promises'
import path from 'node:path'

const escape = text => String(text).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;')

export async function legal(target) {
  const file = process.env.A380_OPERATOR_FILE
  const base = file ? '' : 'https://a380.christianschoenlein.de/'
  const links = `<nav class="legal" lang="de" aria-label="Rechtliches">
    <a href="${base}impressum.html" target="_blank" rel="noopener noreferrer">Impressum</a>
    <a href="${base}datenschutz.html" target="_blank" rel="noopener noreferrer">Datenschutz</a>
  </nav>`
  if (!file) return links
  const operator = JSON.parse(await fs.readFile(file, 'utf8'))
  for (const key of ['name', 'business', 'street', 'city', 'country', 'email', 'vat']) {
    if (!operator[key]?.trim()) throw Error('Missing operator field: ' + key)
  }
  const {name, business, street, city, country, email, vat} =
    Object.fromEntries(Object.entries(operator).map(([k, v]) => [k, escape(v)]))
  const contact = `<address>${name} · ${business}<br>${street}<br>${city} · ${country}<br>
    <a href="mailto:${email}">${email}</a></address>`
  const pages = {
    Impressum: `
      <h2>Anbieter gemäß § 5 DDG und § 18 MStV</h2>
      ${contact}
      <p>Umsatzsteuer-Identifikationsnummer gemäß § 27a UStG<br>${vat}</p>
      <h2>Inhaltlich verantwortlich gemäß § 18 Abs. 2 MStV</h2>
      <p>${name}, Anschrift wie oben.</p>
      <h2>Über die Rekonstruktion</h2>
      <p>Dieses unabhängige Projekt entstand ohne Auftrag oder Unterstützung von Airbus, Lufthansa, Star Alliance oder Rolls-Royce. Die Namen, Logos und die Lackierung dienen der Darstellung des Flugzeugs. Die Marken gehören ihren jeweiligen Inhabern.</p>
      <p>Die Ansichten zeigen ein nach öffentlichen Quellen rekonstruiertes 3D-Modell. Maße, Ausrüstung und Bewegungen sind teilweise angenähert. Für Flugbetrieb, Ausbildung oder Wartung ist das Modell ungeeignet.</p>
      <p>Die MIT-Lizenz für den ursprünglichen Programmcode umfasst weder das Flugzeugmodell noch die Bilder, Tonaufnahmen oder Marken. Einzelheiten stehen in den <a href="https://github.com/Christian-Schoenlein/a380-atlas/blob/main/NOTICE.md">Nutzungshinweisen</a>.</p>
      <p><a href="References.txt">Quellen</a> · <a href="Notices.txt">Softwarelizenzen</a></p>`,
    Datenschutz: `
      <p>Das Modell läuft in deinem Browser. Die Anwendung verwendet keine Werbe- oder Analyse-Cookies und erstellt keine Besucherprofile.</p>
      <h2>Verantwortlicher</h2>
      ${contact}
      <h2>Aufruf der Website</h2>
      <p>Cloudflare, Inc. (USA) liefert die Website und die Modelldateien über Cloudflare Pages und R2 aus. Dabei verarbeitet Cloudflare deine IP-Adresse, Zeitpunkt, angeforderte URL, Browser- und Geräteangaben, gegebenenfalls die verweisende Seite und technische Statusmeldungen.</p>
      <p>Diese Daten ermöglichen die Übertragung und helfen, Ausfälle und Missbrauch zu erkennen. Darin liegt mein berechtigtes Interesse nach Art. 6 Abs. 1 lit. f DSGVO. Ohne die erforderlichen Verbindungsdaten kann der Browser die Website nicht laden. Es besteht keine gesetzliche oder vertragliche Pflicht, sie bereitzustellen.</p>
      <p>Die Anwendung führt kein eigenes Besucherprotokoll. Für die Auslieferung werden die Daten während der Anfrage benötigt. Cloudflare kann technische Protokolle darüber hinaus aufbewahren, soweit dies zur Fehleranalyse, zur Abwehr von Angriffen oder zur Erfüllung gesetzlicher Pflichten erforderlich ist. Die Dauer hängt vom Zweck und bei Vorfällen von der Dauer der Untersuchung ab.</p>
      <p>Unterstützte Browser können bei Verbindungsfehlern einen technischen Bericht an Cloudflare senden. Die Anweisung dafür gilt bis zu sieben Tage. Cloudflare verwirft die IP-Adresse für diesen Bericht nach der Übertragung. <a href="https://developers.cloudflare.com/network-error-logging/">Informationen zu Fehlerberichten</a></p>
      <h2>Verarbeitung außerhalb des EWR</h2>
      <p>Cloudflare verarbeitet Daten auch in den USA. Für Übermittlungen an das zertifizierte US-Unternehmen gilt der Angemessenheitsbeschluss der EU-Kommission zum EU–US Data Privacy Framework. Für andere Übermittlungen ohne Angemessenheitsbeschluss sehen die <a href="https://www.cloudflare.com/cloudflare-customer-dpa/">Bedingungen zur Auftragsverarbeitung</a> EU-Standardvertragsklauseln vor. Dort findest du die Garantien und kannst über die oben genannte Adresse eine Kopie anfordern. Weitere Angaben enthält die <a href="https://www.cloudflare.com/de-de/privacypolicy/">Datenschutzerklärung von Cloudflare</a>.</p>
      <h2>Deine Auswahl für den Einstieg</h2>
      <p>Wenn du unter <a href="takes.html" lang="en">Opening takes</a> mit „Use“ eine Animation auswählst, speichert der Browser die Nummer unter <code>a380.opening</code> im lokalen Speicher. Beim Abspielen und in der Auswahl liest die Anwendung diese Einstellung aus. Sie bleibt auf deinem Gerät, bis du „Zero G“ als Standard wählst oder die Websitedaten löschst. Die Speicherung und der Zugriff dienen ausschließlich dieser gewünschten Funktion (§ 25 Abs. 2 Nr. 2 TDDDG).</p>
      <h2>Kontakt und externe Links</h2>
      <p>Wenn du mir schreibst, nutze ich deine Adresse und deine Nachricht zur Beantwortung deiner Anfrage (Art. 6 Abs. 1 lit. f DSGVO). Ich lösche die Korrespondenz nach Abschluss der Bearbeitung, soweit keine Aufbewahrungspflichten entgegenstehen. Externe Seiten wie GitHub erhalten beim Öffnen eines Links deine Verbindungsdaten. Es gelten die Datenschutzhinweise des jeweiligen Anbieters.</p>
      <h2>Deine Rechte</h2>
      <p>Du kannst Auskunft, Berichtigung, Löschung und Einschränkung der Verarbeitung sowie unter den gesetzlichen Voraussetzungen Datenübertragbarkeit verlangen. Du kannst dich bei einer Datenschutzaufsichtsbehörde beschweren, etwa beim <a href="https://www.lda.bayern.de/de/beschwerde.html">Bayerischen Landesamt für Datenschutzaufsicht</a>. Es gibt keine automatisierten Entscheidungen über dich.</p>
      <h2>Widerspruch nach Art. 21 DSGVO</h2>
      <p>Du kannst der Verarbeitung auf Grundlage berechtigter Interessen jederzeit aus Gründen deiner besonderen Situation widersprechen. Schreibe dafür an <a href="mailto:${email}">${email}</a>. Die Verarbeitung endet dann, außer bei zwingenden überwiegenden schutzwürdigen Gründen oder zur Geltendmachung, Ausübung oder Verteidigung von Rechtsansprüchen.</p>`
  }
  for (const [title, body] of Object.entries(pages)) {
    const other = title === 'Impressum' ? 'Datenschutz' : 'Impressum'
    await fs.writeFile(path.join(target, title.toLowerCase()+'.html'), `<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="color-scheme" content="dark">
  <meta name="referrer" content="no-referrer">
  <title>${title} · A380</title>
  <link rel="icon" href="icon.svg" type="image/svg+xml">
  <style>
    *{box-sizing:border-box}
    body{margin:0;background:linear-gradient(155deg,#173454,transparent 470px),#08121f;color:#d1deec;
      font:400 17px/1.6 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif}
    main{max-width:740px;margin:auto;padding:calc(30px + env(safe-area-inset-top)) max(6%,env(safe-area-inset-left),env(safe-area-inset-right)) 72px;
      box-sizing:content-box;overflow-wrap:anywhere}
    nav{display:flex;justify-content:space-between;font-size:15px}
    a{color:#aad9ff;text-underline-offset:.2em}
    nav a{display:flex;align-items:center;min-height:44px;text-decoration:none}
    a:hover,a:focus-visible{color:white;text-decoration:underline}
    h1,h2{color:#fff;line-height:1.13;letter-spacing:-.04em}
    h1{font-size:clamp(34px,10vw,64px);margin:clamp(40px,7vw,72px) 0 24px}
    h2{font-size:22px;margin:36px 0 12px;letter-spacing:-.02em}
    address{font-style:normal}p{margin:12px 0}
  </style>
</head>
<body><main>
  <nav><a href="./" aria-label="Zurück zum A380">←  A380</a><a href="${other.toLowerCase()}.html">${other}</a></nav>
  <h1>${title}</h1>${body}
</main></body></html>\n`)
  }
  return links
}
