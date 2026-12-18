// The operator's contact details belong in deployment configuration, outside Git.
import fs from 'node:fs/promises'
import path from 'node:path'

const escape = text => String(text).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;')

export async function legal(target) {
  const file = process.env.A380_OPERATOR_FILE
  const base = file ? '' : 'https://a380.christianschoenlein.de/'
  const links = `<nav class="legal" aria-label="Legal">
    <a href="${base}legal.html" target="_blank" rel="noopener noreferrer">Legal notice</a>
    <a href="${base}privacy.html" target="_blank" rel="noopener noreferrer">Privacy</a>
  </nav>
  <script>
    if (document.documentElement.lang === 'de') {
      const nav = document.currentScript.previousElementSibling
      nav.setAttribute('aria-label','Rechtliches')
      nav.children[0].href = '${base}impressum.html'
      nav.children[0].textContent = 'Impressum'
      nav.children[1].href = '${base}datenschutz.html'
      nav.children[1].textContent = 'Datenschutz'
    }
  </script>`
  if (!file) return links
  const operator = JSON.parse(await fs.readFile(file, 'utf8'))
  for (const key of ['name', 'business', 'street', 'city', 'country', 'email', 'vat']) {
    if (!operator[key]?.trim()) throw Error('Missing operator field: ' + key)
  }
  const {name, business, street, city, country, email, vat} =
    Object.fromEntries(Object.entries(operator).map(([k, v]) => [k, escape(v)]))
  const contact = `<address>${name} · ${business}<br>${street}<br>${city} · ${country}<br>
    <a href="mailto:${email}">${email}</a></address>`
  const englishContact = contact.replace(' · Deutschland<br>', ' · Germany<br>')
  const pages = {
    'Legal notice': `
      <h2>Service provider under section 5 DDG and section 18 MStV</h2>
      ${englishContact}
      <p>VAT identification number under section 27a UStG<br>${vat}</p>
      <h2>Responsible for content under section 18(2) MStV</h2>
      <p>${name}, at the address above.</p>
      <h2>About the reconstruction</h2>
      <p>Airbus, Lufthansa, Star Alliance and Rolls-Royce did not commission or support this independent project. Names, logos and livery identify the aircraft. All trademarks belong to their respective owners.</p>
      <p>These views show a 3D model reconstructed from public sources. Some dimensions, equipment and movements are approximate. The model is unsuitable for flight operations, training or maintenance.</p>
      <p>The MIT license for the original code excludes the aircraft model, images, recordings and trademarks. See the <a href="https://github.com/Christian-Schoenlein/a380-atlas/blob/main/NOTICE.md">asset terms</a> for details.</p>
      <p><a href="References.txt">Sources</a> · <a href="Notices.txt">Software licenses</a></p>`,
    'Privacy policy': `
      <p>The model runs in your browser. The viewer uses no advertising or analytics cookies and creates no visitor profiles.</p>
      <h2>Data controller</h2>
      ${englishContact}
      <h2>Visiting this website</h2>
      <p>Cloudflare, Inc. (USA) delivers this site and its model files through Cloudflare Pages and R2. Cloudflare processes your IP address, the time of your request, the requested URL, browser and device information, the referring page if supplied, and technical status messages.</p>
      <p>I have a legitimate interest in delivering the site and detecting outages and abuse under Article 6(1)(f) GDPR. Your browser needs to transmit connection data to load the site. You have no legal or contractual obligation to provide it.</p>
      <p>The viewer keeps no visitor log of its own. Delivery requires connection data for the duration of the request. Cloudflare may retain technical logs for as long as needed to investigate errors, defend against attacks or comply with legal obligations. The period depends on the purpose and, for incidents, the length of the investigation.</p>
      <p>Supported browsers may send Cloudflare a technical report if a connection fails. The reporting instruction lasts up to seven days. Cloudflare discards the IP address for this report after transmission. <a href="https://developers.cloudflare.com/network-error-logging/">More about error reports</a></p>
      <h2>Processing outside the EEA</h2>
      <p>Cloudflare also processes data in the United States. The European Commission’s adequacy decision on the EU–US Data Privacy Framework covers transfers to the certified US company. For other transfers without an adequacy decision, the <a href="https://www.cloudflare.com/cloudflare-customer-dpa/">data processing terms</a> provide for EU standard contractual clauses. You can review these safeguards there or request a copy at the address above. See <a href="https://www.cloudflare.com/privacypolicy/">Cloudflare’s privacy policy</a> for details.</p>
      <h2>Your language and opening animation</h2>
      <p>The viewer uses your browser language by default. When you select EN or DE in the menu, your browser saves that choice under <code>a380.language</code> in local storage. The viewer reads it on subsequent visits until you change it or clear site data. A language specified in a link overrides the preference for that visit.</p>
      <p>When you choose an animation with “Use” on the <a href="takes.html?lang=en">opening takes</a> page, your browser saves its number under <code>a380.opening</code> in local storage. The viewer reads it during playback and selection. It stays on your device until you select the default “Zero G” or clear site data. The viewer stores and reads these settings solely to provide the features you request (section 25(2) no. 2 TDDDG).</p>
      <h2 id="boarding-passes">Virtual boarding passes</h2>
      <p>You can explore every seat without entering a name. If you make a personalized pass, you can use a nickname. Anyone who opens the link or scans the QR code can see the name.</p>
      <p>I rely on my legitimate interest in letting visitors create and share personalized boarding passes without an account (Article 6(1)(f) GDPR).</p>
      <p>Your browser creates the pass and QR code on your device. It puts the name, seat and design after <code>#</code> in the link. Your browser doesn’t send that part to my server. The viewer keeps the name in memory while you edit the pass or view that seat. Your browser history, clipboard or sharing app may keep a copy.</p>
      <h2>Contact and external links</h2>
      <p>If you contact me, I use your address and message to answer your request (Article 6(1)(f) GDPR). I delete the correspondence once I have handled your request unless a retention obligation applies. When you follow an external link, sites such as GitHub receive your connection data. Their own privacy policies apply.</p>
      <h2>Your rights</h2>
      <p>You may request access, correction, erasure and restriction of processing, and data portability where the legal conditions are met. You may lodge a complaint with a data protection authority such as the <a href="https://www.lda.bayern.de/de/beschwerde.html">Bavarian State Office for Data Protection Supervision</a>. There is no automated decision-making about you.</p>
      <h2>Right to object under Article 21 GDPR</h2>
      <p>You may object at any time to processing based on legitimate interests for reasons relating to your particular situation. Email <a href="mailto:${email}">${email}</a>. I will stop processing your data unless I have compelling legitimate grounds that override your interests and rights or need the data to establish, exercise or defend legal claims.</p>`,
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
      <h2>Sprache und Startanimation</h2>
      <p>Die Anwendung richtet sich zunächst nach deiner Browsersprache. Wenn du im Menü EN oder DE wählst, speichert dein Browser diese Wahl unter <code>a380.language</code> im lokalen Speicher. Beim nächsten Besuch liest die Anwendung deine Wahl aus, bis du sie änderst oder die Websitedaten löschst. Eine Sprachangabe im Link hat für diesen Besuch Vorrang.</p>
      <p>Wenn du bei den <a href="takes.html?lang=de">Startanimationen</a> mit „Wählen“ eine Animation auswählst, speichert der Browser die Nummer unter <code>a380.opening</code> im lokalen Speicher. Beim Abspielen und in der Auswahl liest die Anwendung diese Einstellung aus. Sie bleibt auf deinem Gerät, bis du „Zero G“ als Standard wählst oder die Websitedaten löschst. Die Speicherung und der Zugriff dienen ausschließlich den von dir gewünschten Funktionen (§ 25 Abs. 2 Nr. 2 TDDDG).</p>
      <h2 id="boarding-passes">Virtuelle Bordkarten</h2>
      <p>Du kannst jeden Sitzplatz ohne Namensangabe erkunden. Für eine persönliche Bordkarte kannst du auch einen Spitznamen verwenden. Wer den Link öffnet oder den QR-Code scannt, sieht den Namen.</p>
      <p>Ich habe ein berechtigtes Interesse daran, dass Besucher persönliche Bordkarten ohne Benutzerkonto erstellen und teilen können. Rechtsgrundlage ist Art. 6 Abs. 1 lit. f DSGVO.</p>
      <p>Dein Browser erstellt die Bordkarte und den QR-Code auf deinem Gerät. Name, Sitzplatz und Design stehen im Link hinter dem <code>#</code>. Diesen Teil sendet dein Browser nicht an meinen Server. Die Anwendung hält den Namen im Arbeitsspeicher, solange du die Bordkarte bearbeitest oder den Sitzplatz ansiehst. Eine Kopie kann im Browserverlauf, in der Zwischenablage oder in der App bleiben, über die du den Link teilst.</p>
      <h2>Kontakt und externe Links</h2>
      <p>Wenn du mir schreibst, nutze ich deine Adresse und deine Nachricht zur Beantwortung deiner Anfrage (Art. 6 Abs. 1 lit. f DSGVO). Ich lösche die Korrespondenz nach Abschluss der Bearbeitung, soweit keine Aufbewahrungspflichten entgegenstehen. Externe Seiten wie GitHub erhalten beim Öffnen eines Links deine Verbindungsdaten. Es gelten die Datenschutzhinweise des jeweiligen Anbieters.</p>
      <h2>Deine Rechte</h2>
      <p>Du kannst Auskunft, Berichtigung, Löschung und Einschränkung der Verarbeitung sowie unter den gesetzlichen Voraussetzungen Datenübertragbarkeit verlangen. Du kannst dich bei einer Datenschutzaufsichtsbehörde beschweren, etwa beim <a href="https://www.lda.bayern.de/de/beschwerde.html">Bayerischen Landesamt für Datenschutzaufsicht</a>. Es gibt keine automatisierten Entscheidungen über dich.</p>
      <h2>Widerspruch nach Art. 21 DSGVO</h2>
      <p>Du kannst der Verarbeitung auf Grundlage berechtigter Interessen jederzeit aus Gründen deiner besonderen Situation widersprechen. Schreibe dafür an <a href="mailto:${email}">${email}</a>. Die Verarbeitung endet dann, außer bei zwingenden überwiegenden schutzwürdigen Gründen oder zur Geltendmachung, Ausübung oder Verteidigung von Rechtsansprüchen.</p>`
  }
  const routes = {
    'Legal notice': ['en','legal','Privacy policy','Impressum'],
    'Privacy policy': ['en','privacy','Legal notice','Datenschutz'],
    Impressum: ['de','impressum','Datenschutz','Legal notice'],
    Datenschutz: ['de','datenschutz','Impressum','Privacy policy']
  }
  for (const [title, body] of Object.entries(pages)) {
    const [lang, fileName, other, translation] = routes[title]
    const [alternate, translatedFile] = routes[translation]
    await fs.writeFile(path.join(target, fileName+'.html'), `<!doctype html>
<html lang="${lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="color-scheme" content="dark">
  <meta name="referrer" content="no-referrer">
  <link rel="alternate" hreflang="${alternate}" href="${translatedFile}.html">
  <title>${title} · A380</title>
  <link rel="icon" href="icon.svg" type="image/svg+xml">
  <style>
    *{box-sizing:border-box}
    body{margin:0;background:linear-gradient(155deg,#173454,transparent 470px),#08121f;color:#d1deec;
      font:400 17px/1.6 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif}
    main{max-width:740px;margin:auto;padding:calc(30px + env(safe-area-inset-top)) max(6%,env(safe-area-inset-left),env(safe-area-inset-right)) 72px;
      box-sizing:content-box;overflow-wrap:anywhere}
    nav{display:flex;gap:16px;flex-wrap:wrap;font-size:15px}nav a:first-child{margin-right:auto}
    a{color:#aad9ff;text-underline-offset:.2em}
    nav a{display:flex;align-items:center;min-height:44px;text-decoration:none}
    a:hover,a:focus-visible{color:white;text-decoration:underline}
    h1,h2{color:#fff;line-height:1.13;letter-spacing:-.04em}
    h1{font-size:clamp(34px,10vw,64px);margin:clamp(40px,7vw,72px) 0 24px}
    h2{font-size:22px;margin:36px 0 12px;letter-spacing:-.02em}
    h2:target{scroll-margin-top:calc(22px + env(safe-area-inset-top))}
    address{font-style:normal}p{margin:12px 0}
  </style>
</head>
<body><main>
  <nav><a href="./?lang=${lang}" aria-label="${lang==='de'?'Zurück zum A380':'Back to the A380'}">←  A380</a>
    <a href="${routes[other][1]}.html">${other}</a>
    <a lang="${alternate}" hreflang="${alternate}" href="${translatedFile}.html">${alternate==='de'?'Deutsch':'English'}</a></nav>
  <h1>${title}</h1>${body}
</main></body></html>\n`)
  }
  return links
}
