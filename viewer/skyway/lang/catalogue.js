// Display names only. The binary catalogue, filenames, camera IDs and object
// paths stay in their source language so the model and saved links stay stable.
// A # preserves the corresponding numeric field, including leading zeroes.
const labels = new Map()
function register(block) {
  for (const row of block.trim().split('\n')) {
    if (!row) continue
    const [en, de] = row.split('|')
    labels.set(en, de)
  }
}

register(`
Aircraft|Flugzeug
Airframe|Flugzeugzelle
Assembly|Montage
Avionics|Avionik
Boarding|Einstieg
Body and empennage|Rumpf und Leitwerk
Business|Business Class
Cabin liners|Kabinenverkleidungen
Cabin services|Kabinentechnik
Cabin ventilation and wiring|Kabinenlüftung und Verkabelung
Cabin|Kabine
Lavatories|Waschräume
Partitions and crew stations|Trennwände und Crewplätze
Cargo|Fracht
Centre wing box & environmental control|Mittelflügelkasten und Klimaanlage
Cooling|Kühlung
Crew rest|Ruheraum der Crew
Cruise|Reiseflug
Cutaway|Schnittmodell
Departure|Start
Economy|Economy Class
Empennage|Leitwerk
Engine access|Triebwerkszugang
Engine accessories|Triebwerksanbaugeräte
Engine cases|Triebwerksgehäuse
Engines|Triebwerke
Fan case|Fangehäuse
First|First Class
Flexible wing|Flexibler Flügel
Flight crew accommodation|Ruheräume der Cockpitcrew
Flight deck|Cockpit
Forward electronics & radome|Bugelektronik und Radom
Four engines|Vier Triebwerke
Full-length beds|Flachbetten
Fuselage|Rumpf
Galley|Bordküche
Gear inspection|Fahrwerksinspektion
Gear retraction|Fahrwerk einfahren
High lift|Hochauftrieb
Inside the core|Im Kerntriebwerk
Landing gear|Fahrwerk
Lights out|Nachtruhe
Lower deck|Unterdeck
freight & cabin crew rest|Fracht und Ruheraum der Kabinencrew
Main deck|Hauptdeck
Main gear bays|Hauptfahrwerksschächte
Main gear|Hauptfahrwerk
Main|Hauptdeck
Upper|Oberdeck
Cabin floor & side panels|Kabinenboden und Seitenwände
Headliners & overhead storage|Deckenverkleidung und Gepäckfächer
Night flight|Nachtflug
Nose gear|Bugfahrwerk
Forward fold|Nach vorn eingeklappt
Nose to tail|Vom Bug bis zum Heck
Open panels|Offene Klappen
Radome and antenna|Radom und Antenne
Running engine|Laufendes Triebwerk
Seats|Sitze
Section #|Sektion #
Tail services & auxiliary power|Hecksysteme und Hilfstriebwerk
Sections|Schnitte
Service|Bordservice
Galleys|Bordküchen
Stairs & flight deck approach|Treppen und Cockpitzugang
Tail compartment|Heckraum
Tailplane structure|Höhenleitwerksstruktur
Three decks|Drei Decks
Three shafts|Drei Wellen
Three-view|Dreiseitenansicht
Study|Detailstudie
Twilight|Dämmerung
Undercarriage|Fahrwerk
Upper deck|Oberdeck
Wheels up|Fahrwerk eingefahren
Wing|Tragfläche
Wing box|Flügelkasten
Wing root & fairing|Flügelwurzel und Verkleidung
Wings|Tragflächen
Aerials & exterior lighting|Antennen und Außenbeleuchtung
Structure|Struktur
Systems|Systeme
Exterior|Außenansicht
On board|An Bord
In motion|In Bewegung
Cabin walk|Kabinenrundgang
Pressure shell|Druckhülle
Cabin structure|Kabinenstruktur
Passenger decks|Passagierdecks
Powerplants|Triebwerke
Tail|Heck
Forward equipment|Bugausrüstung
Centre section|Mittelsektion
Tail structure|Heckstruktur
Cabin air and cooling|Kabinenluft und Kühlung
Flight crew and nose section|Cockpitcrew und Bugsektion
Boarding and loading|Einstieg und Beladung
Orthographic views|Parallelprojektionen
Extended wing surfaces|Ausgefahrene Auftriebshilfen
separated decks|Getrennte Decks
Stowed gear|Eingefahrenes Fahrwerk
Running cutaway|Schnittmodell im Betrieb
Axial section|Längsschnitt
Three rotors|Drei Rotoren
Four fitted Trents|Vier montierte Trent-Triebwerke
Landing gear study|Fahrwerksstudie
Exploded assembly|Explosionsansicht
Turndown|Schlafposition
After lights out|Nach dem Lichtlöschen
Workshop|Wartung
Studio|Studio
Longitudinal section|Längsschnitt
Wing structure|Flügelstruktur
Pressure bulkhead|Druckschott
Nose and weather antenna|Bug und Wetterradarantenne
Avionics and nose wheel bay|Avionik und Bugfahrwerksschacht
Flight crew cabins|Ruhekabinen der Cockpitcrew
Forward staircase|Vordere Treppe
Aft staircase|Hintere Treppe
Antennas and exterior lights|Antennen und Außenbeleuchtung
Main cabin ceiling and lockers|Decke und Gepäckfächer im Hauptdeck
Upper cabin ceiling and lockers|Decke und Gepäckfächer im Oberdeck
Main deck looms and air supply|Kabelbäume und Luftversorgung im Hauptdeck
Upper deck looms and air supply|Kabelbäume und Luftversorgung im Oberdeck
Lower deck and freight|Unterdeck und Fracht
Cabin crew rest|Ruheraum der Kabinencrew
Water and waste tanks|Wasser- und Abwassertanks
Centre wing box|Mittelflügelkasten
Cooling and air conditioning|Kühlung und Klimaanlage
Fin and double rudder|Seitenflosse und geteiltes Seitenruder
Stabiliser drives and auxiliary power|Leitwerksantriebe und Hilfstriebwerk
Tailpipe and position light|Abgasrohr und Positionslicht
Pylon #|Triebwerkspylon #
Engine #|Triebwerk #
Nacelle #|Triebwerksgondel #
Crew rest ceiling|Decke des Ruheraums
Freight hold ceilings|Frachtraumdecken
Port freight liners|Frachtraumverkleidung links
outer shell|Außenhaut
liners and door surrounds|Verkleidungen und Türrahmen
frames and stringers|Spanten und Stringer
belly panels|Rumpfunterseitenverkleidung
wing and flight controls|Tragfläche und Steuerflächen
top wing cover and stencils|Flügeloberschale und Beschriftung
tailplane and elevators|Höhenflosse und Höhenruder
wing gear|Flügelfahrwerk
body gear|Rumpffahrwerk
wing wheel well|Flügelfahrwerksschacht
body wheel well|Rumpffahrwerksschacht
Nose gear doors|Bugfahrwerksklappen
Wing gear doors|Flügelfahrwerksklappen
Body gear doors|Rumpffahrwerksklappen
APU doors|APU-Klappen
APU intake|APU-Lufteinlass
Radome|Radom
Weather antenna|Wetterradarantenne
Weather tilt|Antennenneigung
E# fan doors|E# Fanverkleidungen
E# aft cowls|E# Hintere Verkleidungen
Spoilers|Störklappen
Ailerons|Querruder
Elevator|Höhenruder
Rudder|Seitenruder
Steering|Lenkung
Thrust|Schub
Main bins|Gepäckfächer im Hauptdeck
Main shades|Sonnenblenden im Hauptdeck
Upper bins|Gepäckfächer im Oberdeck
Upper shades|Sonnenblenden im Oberdeck
Economy trays|Economy-Klapptische
Premium trays|Premium-Klapptische
First beds|First-Class-Betten
Business beds|Business-Class-Betten
Cabin service|Kabinenservice
IP speed|Mitteldruckdrehzahl
HP speed|Hochdruckdrehzahl
In flight|Im Flug
Seat #A|Sitz #A
Bed|Bett
Seat|Sitz
`)

// Camera titles, gallery captions and alternate names in the search index.
register(`
Open rotor|Freigelegter Rotor
Compressor train|Verdichterstufen
Turbines|Turbinen
Combustor|Brennkammer
Fan boss|Fannabe
Engine core|Kerntriebwerk
Cowl off|Verkleidung abgenommen
Oil system|Ölsystem
Sight glass|Schauglas
Engine control|Triebwerkssteuerung
Gearbox|Getriebe
Reverser|Schubumkehr
Main trucks|Hauptfahrwerksdrehgestelle
Wing pintle|Lagerzapfen am Flügel
Drag brace|Längsstrebe
Main bay|Hauptfahrwerksschacht
Side stay|Seitenstrebe
Bogie|Drehgestell
Hydraulic lines|Hydraulikleitungen
Weather array|Wetterradarantenne
Equipment racks|Geräteträger
Line replaceable units|Austauschbare Geräte
Nose gear well|Bugfahrwerksschacht
Cross-bracing|Kreuzverstrebung
Shear ties|Schubverbinder
Packs|Klimageräte
Refrigeration|Kälteanlage
Tail bay|Heckraum
Auxiliary power|Hilfstriebwerk
Pitch trim|Höhentrimmung
Starter and gearbox|Anlasser und Getriebe
Open tail|Geöffnetes Heck
Rudder drive|Seitenruderantrieb
Upper fin|Obere Seitenflosse
Tailplane|Höhenleitwerk
Trim tank|Trimmtank
Inner elevator|Inneres Höhenruder
Surge bay|Überlaufkammer
Climate systems|Klimasysteme
Cooling plant|Kühlanlage
Air generation unit|Luftaufbereitung
Coolant loops|Kühlkreisläufe
Belly heat exchangers|Wärmetauscher unter dem Rumpf
Nose section|Bugsektion
Crew spaces|Crewräume
Forward crown|Vorderer Rumpfscheitel
Upper electronics|Obere Elektronik
Panel installation|Paneeleinbau
Pressure floor|Druckboden
At the stand|An der Parkposition
Boarding door|Einstiegstür
On the threshold|An der Türschwelle
Upper entrance|Oberdeckeinstieg
Door carriage|Türführung
Service side|Serviceseite
Forward cargo door|Vordere Frachttür
Loading sill|Ladekante
Aft freight|Hinterer Frachtraum
Inside the hold|Im Frachtraum
Bulk hatch|Gepäckraumklappe
Luggage net|Gepäcknetz
Cross sections|Querschnitte
Three stations|Drei Schnittpositionen
First over Premium|First über Premium Economy
Above the centre box|Über dem Mittelflügelkasten
Economy over baggage|Economy über dem Gepäckraum
Cut barrel|Aufgeschnittener Rumpf
Rows # and #|Reihen # und #
Two cabins|Zwei Kabinen
Profile|Seitenansicht
Front|Vorderansicht
Plan|Draufsicht
Starboard profile|Rechte Seitenansicht
Belly view|Unteransicht
Rear view|Heckansicht
Horizon plan|Draufsicht am Horizont
Spoiler panels|Störklappen
Landing flaps|Landeklappen
Slats and engines|Vorflügel und Triebwerke
Slat tracks extended|Ausgefahrene Vorflügelführungen
Droop nose|Absenkbare Flügelnase
Deflected tracks|Ausgeschwenkte Führungen
Flap linkage|Klappengestänge
Raised spoiler ram|Ausgefahrener Störklappenzylinder
Flap profile|Klappenprofil
Over the spoilers|Über den Störklappen
On the rollout|Beim Ausrollen
Above the cabin|Über der Kabine
Supply trunks|Zuluftkanäle
Cable trays|Kabeltrassen
Upper branches|Obere Abzweige
Main deck services|Hauptdeckversorgung
Interdeck|Zwischendecke
Sunward|Zur Sonne
Abeam|Querab
Head-on|Frontalansicht
Trailing|Von hinten
Underwing|Unter dem Flügel
Lower fairing|Untere Verkleidung
Fan and pylon|Fan und Pylon
Upper view|Von oben
Into the light|Ins Licht
Starboard|Rechts
Port|Links
Registration|Kennzeichen
Quartering|Schrägansicht
Window at #A|Fenster an Sitz #A
Upper window|Oberdeckfenster
From the observer seats|Von den Beobachtersitzen
Captain|Kapitän
First at altitude|First Class im Reiseflug
Business at altitude|Business Class im Reiseflug
Aisle at altitude|Kabinengang im Reiseflug
Wing from the aft cabin|Tragfläche aus der Heckkabine
Above the clouds|Über den Wolken
Beyond the glass|Hinter der Scheibe
Wingtip|Flügelspitze
Four fans|Vier Fans
Outboard engine|Äußeres Triebwerk
Number two|Triebwerk zwei
Wing wheels|Räder am Flügelfahrwerk
Body wheels|Räder am Rumpffahrwerk
Nose recess|Bugfahrwerksnische
Complete main gear|Gesamtes Hauptfahrwerk
Body leg|Rumpffahrwerksbein
Radial wheel|Radialreifen
Nose linkage|Bugfahrwerksgestänge
Moonlight|Mondlicht
Atlantic crossing|Atlantiküberquerung
Navigation lights|Positionslichter
Late departure|Spätstart
Logo light|Logobeleuchtung
Port side|Linke Seite
Crown lighting|Deckenbeleuchtung
Flowers|Blumen
Night map|Nachtkarte
Business Class|Business Class
Business aisle|Gang der Business Class
Reading chair|Lesesessel
Upper Economy|Economy im Oberdeck
Rear stair|Hecktreppe
From #A|Von Sitz #A
Seatback map|Karte am Sitzbildschirm
Under the staircase|Unter der Treppe
Forward stairs|Vordere Treppe
Leading edge|Vorderkante
Open engine|Offenes Triebwerk
Fan disc and splitter|Fanscheibe und Strömungsteiler
Eight compressor stages|Acht Verdichterstufen
Compressor discharge|Verdichteraustritt
Opposite rotation|Gegenläufige Drehung
Five turbine stages|Fünf Turbinenstufen
Tail bearing carrier|Hinterer Lagerträger
Centreline|Mittellinie
Fan hub|Fannabe
IP load path|Kraftfluss der Mitteldruckwelle
Roller race|Rollenlaufbahn
Spool location|Wellenlagerung
Three concentric shafts|Drei konzentrische Wellen
High pressure rotor|Hochdruckrotor
Flame tube|Flammrohr
Injector ring|Einspritzring
Turbine discs|Turbinenscheiben
Exhaust frame|Abgasrahmen
Drive shaft|Antriebswelle
Casework|Gehäuse
Exhaust flange|Abgasflansch
Bypass and struts|Nebenstromkanal und Streben
Variable vanes|Verstellbare Leitschaufeln
Fuel manifolds|Kraftstoffverteiler
Service units|Versorgungseinheiten
Low pressure|Niederdruck
Intermediate pressure|Mitteldruck
High pressure|Hochdruck
Counter-rotation|Gegenlauf
Forward quarter|Schräg von vorn
Profile section|Längsschnitt
Wing and decks|Flügel und Decks
Flight crew|Cockpitcrew
Avionics to First|Von der Avionik zur First Class
Bunks and cabins|Kojen und Kabinen
Inboard section|Innerer Schnitt
Outboard section|Äußerer Schnitt
Aft service bays|Hintere Technikräume
Tail unit|Leitwerk
Installed engines|Montierte Triebwerke
On the ramp|Auf dem Vorfeld
From the threshold|Von der Türschwelle
Inlet ring|Einlaufring
Primary nozzle|Kernstromdüse
Climb|Steigflug
Nose doors|Bugfahrwerksklappen
Wing doors|Flügelfahrwerksklappen
Body trucks|Rumpffahrwerksdrehgestelle
Across the centreline|Über die Mittellinie
Main wheels|Hauptfahrwerksräder
Wing bay|Flügelfahrwerksschacht
Door closure|Klappenschluss
Gear stowed|Fahrwerk eingefahren
Five units|Fünf Fahrwerke
Twenty main wheels|Zwanzig Hauptfahrwerksräder
Nose truck|Bugfahrwerksräder
Unloaded wheels|Entlastete Räder
Aft tilt|Nach hinten geneigt
Nose strut|Bugfahrwerksfederbein
Folding stays|Knickstreben
Aft swing|Nach hinten geschwenkt
Forward jack|Vorderer Stellzylinder
Stowed wheels|Eingefahrene Räder
Retracted trucks|Eingefahrene Drehgestelle
Exploded view|Explosionsansicht
All assemblies|Alle Baugruppen
Front elevation|Vorderansicht
Cabin stack|Kabinen übereinander
The forward stations|Vordere Stationen
Suspended cabins|Schwebende Kabinen
Under the ceiling|Unter der Decke
Cargo and crew spaces|Fracht- und Crewräume
Port wing assembly|Linke Flügelbaugruppe
Between the wing skins|Zwischen den Flügelschalen
Engines and pylons|Triebwerke und Pylone
Gear and fairings|Fahrwerk und Verkleidungen
Tail assembly|Heckbaugruppe
Skin and structure|Außenhaut und Struktur
Flight deck module|Cockpitmodul
Bare engine and nacelle|Freigelegtes Triebwerk und Gondel
Pillows and maple|Kissen und Ahornholz
The turned cover|Zurückgeschlagene Decke
A view from #A|Blick von Sitz #A
D and G|D und G
Window ledge|Fensterablage
First Class aisle|Gang der First Class
Parallel pair|Paralleles Sitzpaar
Twin consoles|Doppelkonsole
Under the screen|Unter dem Bildschirm
Two in the middle|Zwei Mittelsitze
The central V|V-förmige Mittelsitze
Linen and webbing|Bettwäsche und Gurtband
Row #|Reihe #
Aft Business|Hintere Business Class
By the window|Am Fenster
Open airframe|Geöffnete Flugzeugzelle
Four open nacelles|Vier offene Gondeln
Antenna drive|Antennenantrieb
Attachment sockets|Aufnahmebuchsen
Trent # access|Wartungszugang zum Trent #
Accessory gearbox|Hilfsgerätegetriebe
Inboard reverser|Innere Schubumkehr
Outboard exhaust|Äußere Schubdüse
Starboard pair|Rechtes Triebwerkspaar
Nose wheel bay|Bugfahrwerksschacht
Forward well|Vorderer Fahrwerksschacht
Wing gear bay|Flügelfahrwerksschacht
Main bays|Hauptfahrwerksschächte
Body gear bay|Rumpffahrwerksschacht
Tail doors|Heckklappen
Under the tail|Unter dem Heck
Door structure|Klappenstruktur
Panel #BL|Verkleidung #BL
Climbing away|Im Steigflug
Fan and inboard slats|Fan und innere Vorflügel
Nose gear fold|Bugfahrwerk beim Einklappen
Wing and body gear|Flügel- und Rumpffahrwerk
The last wheels|Die letzten Räder
Flap carriages|Klappenschlitten
Inboard droop nose|Innere absenkbare Flügelnase
Over the wing|Über der Tragfläche
Control pedestal|Mittelkonsole
Rudders and elevators|Seiten- und Höhenruder
Wing deflection|Flügelbiegung
En route|Unterwegs
Port quarter|Schräg von links
Runway|Startbahn
Flight line|Flugzeugreihe
Aerial|Luftaufnahme
Taxi|Rollfahrt
Head on|Frontalansicht
Tail quarter|Schräg von hinten
Approach|Anflug
Nose quarter|Schräg von vorn
Flight windows|Cockpitfenster
Port door|Linke Tür
Forward entrance|Vorderer Einstieg
Stairs|Treppe
Over the stairs|Über der Treppe
Upper landing|Oberes Treppenpodest
First entrance|Einstieg zur First Class
First Class cabin|First-Class-Kabine
Window seat|Fensterplatz
Ottoman and table|Fußhocker und Tisch
First window|Fenster der First Class
First washroom|Waschraum der First Class
Vanity|Waschtisch
Coffee station|Kaffeestation
Ovens|Öfen
Business Class seats|Business-Class-Sitze
Reading lights|Leselampen
Jumpseats|Klappsitze der Crew
Rear cabin|Hintere Kabine
Aft landing|Hinteres Treppenpodest
Aft stair|Hecktreppe
Standard lavatory|Standardwaschraum
Accessible lavatory|Barrierefreier Waschraum
Cabin bags|Handgepäck
Economy seats|Economy-Sitze
Economy aisle|Gang der Economy Class
Along the main deck|Durch das Hauptdeck
Carts|Servierwagen
Premium seat|Premium-Sitz
Premium aisle|Gang der Premium Economy
Overhead|Deckenpanel
Thrust levers|Schubhebel
Observer seats|Beobachtersitze
Flight corridor|Cockpitgang
Pilot berth|Pilotenkoje
Crown berth|Koje im Deckenbereich
Flight crew lavatory|Waschraum der Cockpitcrew
Crew rest entrance|Eingang zum Ruheraum
Crew rest cabin|Ruhekabine der Crew
Bunk|Koje
LD# containers|LD#-Container
Pallet freight|Palettenfracht
Baggage|Gepäck
Fan blades|Fanschaufeln
Wing gear|Flügelfahrwerk
Body gear|Rumpffahrwerk
Tracks|Führungen
Tail cone|Heckkonus
From the apron|Vom Vorfeld
Arrival|Ankunft
Window surround|Fensterrahmen
Painted fasteners|Lackierte Befestigungen
Door handle|Türgriff
Stepped cockpit glazing|Abgestufte Cockpitverglasung
Upper windows|Oberdeckfenster
From the tail|Vom Heck
Catalogue|Katalog
Three-quarter plan|Schräge Draufsicht
Taxiway|Rollbahn
Broadside|Seitenansicht
Across three decks|Über drei Decks
Cabin section|Kabinenschnitt
Cabin entrance|Kabineneingang
Forward section|Vordere Sektion
Crew compartment|Crewabteil
Mid section|Mittelsektion
Aft section|Hecksektion
Decks|Decks
Deck plans|Deckpläne
Forward tiers|Vordere Ebenen
Upper overhead|Oberdeck von oben
Upper balcony|Oberes Podest
First layout|Grundriss der First Class
Upper pantry|Bordküche im Oberdeck
Business layout|Grundriss der Business Class
Tail layout|Heckgrundriss
First suites|First-Class-Suiten
Aft stair section|Schnitt durch die Hecktreppe
Main overhead|Hauptdeck von oben
Main balcony|Hauptdeckpodest
Cockpit layout|Cockpitgrundriss
Premium layout|Grundriss der Premium Economy
Economy layout|Grundriss der Economy Class
Aft layout|Hinterer Grundriss
Double aisle|Zwei Kabinengänge
Emergency aisle|Fluchtweg
Lower overhead|Unterdeck von oben
Below the cabin|Unter der Kabine
Forward freight|Vorderer Frachtraum
Bunk layout|Kojenplan
Baggage layout|Gepäckverteilung
Freight dollies|Frachtwagen
Containers|Container
Pallet straps|Palettengurte
Bare airframe|Freigelegte Flugzeugzelle
Airframe plan|Draufsicht der Flugzeugzelle
Frame elevation|Spantenansicht
Frames and stringers|Spanten und Stringer
Window doublers|Fensterverstärkungen
Floor beams|Bodenquerträger
Rear pressure bulkhead|Hinteres Druckschott
Cockpit framework|Cockpitgerüst
Keel tanks|Kieltanks
Open wing|Geöffnete Tragfläche
Spar caps|Holmgurte
Rib lightening holes|Erleichterungsbohrungen der Rippen
Wing from above|Tragfläche von oben
Slat tracks|Vorflügelführungen
Spoiler actuator|Störklappenantrieb
Electrohydrostatic drive|Elektrohydrostatischer Antrieb
Control bays|Steuerräume
Slat heating|Vorflügelheizung
Flap drive|Klappenantrieb
Landing|Landung
Premium|Premium Economy
Coffee|Kaffee
Accessible|Barrierefrei
Aisle #|Gang #
Pressure dome|Druckkalotte
Three levels|Drei Ebenen
Cabin lights|Kabinenbeleuchtung
Hero|Gesamtansicht
Apron|Vorfeld
Pallet|Palette
Welcome|Empfang
Saloon|First-Class-Kabine
Inside the wing|Im Flügel
Pilot lavatory|Pilotenwaschraum
Main panorama|Hauptdeckpanorama
Entrance|Einstieg
Portrait|Frontalansicht
Reverse view|Blick zurück
Ladder|Leiter
Thrust quadrant|Schubhebelkonsole
Behind|Von hinten
Main door|Haupttür
Washroom|Waschraum
Rear stairs|Hecktreppe
Freight|Fracht
Engine|Triebwerk
`)

register(`
Weather radar|Wetterradar
Electronics racks|Elektronikgestelle
Upper avionics|Obere Avionik
First Class washroom|Waschraum der First Class
Two passenger decks|Zwei Passagierdecks
Upper-deck lavatory|Waschraum im Oberdeck
Economy #A|Economy-Sitz #A
Cabin crew station|Platz der Kabinencrew
Aft main cabin|Hintere Hauptkabine
Rear staircase|Hecktreppe
Forward hold|Vorderer Frachtraum
Water tanks|Wassertanks
Bulk baggage|Loses Gepäck
Wings and controls|Flügel und Steuerflächen
Leading-edge slats|Vorflügel
Trailing-edge flaps|Hinterkantenklappen
Outboard aileron|Äußeres Querruder
Spars|Flügelholme
Wing ribs|Flügelrippen
Wingtip fence|Flügelendplatte
Trent 970 engines|Trent-970-Triebwerke
Nacelle|Triebwerksgondel
Fan and spinner|Fan und Spinner
Compressor|Verdichter
Low-pressure turbine|Niederdruckturbine
Tail section|Hecksektion
Auxiliary power unit|Hilfstriebwerk
Lower rudder|Unteres Seitenruder
Upper rudder|Oberes Seitenruder
`)

// Explanations in the interactive cutaway.
register(`
The radome lifts away in the equipment study to reveal the antenna, its yoke and support frame.|In der Detailansicht hebt sich das Radom und gibt den Blick auf die Antenne, ihren Schwenkbügel und den Tragrahmen frei.
Equipment shelves fill the space below the flight deck. The removable units have faceplates, handles and individual cable runs.|Unter dem Cockpit stehen die Elektronikgestelle. Die austauschbaren Geräte haben eigene Frontplatten, Griffe und Kabelstränge.
Look between the pilots’ seats for the centre pedestal. The overhead console, sidesticks and displays are separate assemblies.|Zwischen den Pilotensitzen liegt die Mittelkonsole. Deckenpanel, Sidesticks und Bildschirme sind eigenständige Baugruppen.
The two nose wheels turn forward as they retract. Play the gear study to follow the strut and the folding stay.|Beim Einfahren schwenken die beiden Bugräder nach vorn. In der Fahrwerksanimation kannst du verfolgen, wie sich Federbein und Knickstrebe bewegen.
A second equipment space occupies the crown over the flight deck. Its racks fit the curve of the forward shell.|Über dem Cockpit liegt ein zweiter Elektronikraum. Seine Geräteträger folgen der Wölbung des Rumpfs.
The straight flight of stairs links the main entrance to the First Class landing. The two passenger floors are 2.75 m apart here.|Die gerade Treppe verbindet den Haupteinstieg mit dem Podest der First Class. Die beiden Passagierdecks liegen hier 2,75 m auseinander.
The forward washrooms follow the narrowing upper deck. The vanity includes the mirror, rose and separate tap fittings.|Die vorderen Waschräume folgen dem schmaler werdenden Oberdeck. Am Waschtisch siehst du einen Spiegel, eine Rose und einzeln modellierte Armaturen.
Eight places in two rows. The window seats face their own ottomans, with privacy screens along the aisle.|Acht Plätze in zwei Reihen. Gegenüber jedem Fensterplatz steht ein eigener Fußhocker. Zum Gang hin gibt es Sichtschutzwände.
The 52 wider seats occupy the front of the main deck. Each has a folding table that stows in the armrest.|Die 52 breiteren Sitze liegen vorn im Hauptdeck. Der Klapptisch verschwindet jeweils in der Armlehne.
This door separates the aisle from a fitted washroom. The washroom study shows the basin and folding fittings.|Hinter dieser Tür liegt ein komplett eingerichteter Waschraum. In der Detailansicht siehst du das Waschbecken und die klappbaren Einbauten.
The paired seats angle toward their shared centre furniture. There are 78 Business Class places on the upper deck.|Die Sitze jedes Paars sind zur gemeinsamen Mittelkonsole hin geneigt. Im Oberdeck gibt es 78 Plätze in der Business Class.
One of 371 Economy places across the two passenger decks. The seat view looks out from the modelled eye position.|Einer von 371 Economy-Plätzen auf beiden Passagierdecks. Die Sitzansicht zeigt den Blick aus der modellierten Augenhöhe.
Folding seats leave space for the cross aisle while the doors are in use. The service panels and interphones sit beside them.|Die Klappsitze halten den Quergang an den Türen frei. Daneben befinden sich Bedienfelder und Bordtelefone.
The rear banks narrow in steps as the fuselage tapers. Two aisles lead to the last main-deck doors.|Zum Heck hin verjüngt sich der Rumpf und die Sitzreihen werden stufenweise schmaler. Zwei Gänge führen zu den letzten Türen im Hauptdeck.
A smaller Economy cabin sits aft of Business Class on the upper deck, just ahead of the rear staircase.|Hinter der Business Class liegt im Oberdeck eine kleinere Economy-Kabine direkt vor der Hecktreppe.
The curved staircase sits just forward of the pressure bulkhead. Its handrails trace the turn down to the main deck.|Die geschwungene Treppe liegt unmittelbar vor dem Druckschott. Die Handläufe folgen der Biegung bis ins Hauptdeck.
The LD3 containers have a sloping lower corner to follow the fuselage. Roller tracks and transfer decks run underneath.|Die abgeschrägte Unterkante der LD3-Container folgt der Rumpfform. Darunter verlaufen Rollenbahnen und Übergabeplattformen.
A ladder leads down to 12 curtained berths with reading lights, bedding and personal storage.|Eine Leiter führt hinunter zu zwölf Kojen mit Vorhängen, Leselampen, Bettzeug und persönlichem Stauraum.
Horizontal cylindrical reservoirs share the space between the floor beams and the lower structure.|Die zylindrischen Tanks liegen waagerecht zwischen den Bodenquerträgern und der unteren Rumpfstruktur.
Crossed straps hold the stacked boxes on their base. A separate set of rollers supports the pallet underneath.|Über Kreuz gespannte Gurte sichern die gestapelten Kisten auf der Palette. Darunter trägt eine eigene Rollenbahn die Last.
Individual cases occupy the tapered hold behind the pallet positions. The small cargo hatch opens inward.|Die einzelnen Koffer liegen im schmal zulaufenden Frachtraum hinter den Paletten. Die kleine Frachttür öffnet nach innen.
The domed closure separates the occupied fuselage from the unpressurised tail. The spiral staircase sits just ahead of it.|Das gewölbte Schott trennt die Druckkabine vom drucklosen Heck. Direkt davor liegt die Wendeltreppe.
Six slats per wing move on tracks. Two inboard droop-nose panels change the leading-edge shape closer to the fuselage.|Pro Flügel fahren sechs Vorflügel auf Führungsschienen aus. Näher am Rumpf verändern zwei absenkbare Flügelnasen das Profil der Vorderkante.
Three flap panels on each wing travel out and down. The fairings below the wing enclose their carriages.|Drei Landeklappen pro Flügel fahren nach hinten und unten aus. Die Verkleidungen unter dem Flügel umschließen die Klappenschlitten.
Three ailerons occupy the outer trailing edge on each wing. Open the wing to see the actuators behind them.|An der äußeren Hinterkante jeder Tragfläche sitzen drei Querruder. Öffne den Flügel, um ihre Antriebe zu sehen.
Spanwise spar webs and caps link the wing root to the tip. Removing the upper cover exposes the stiffeners.|Holmstege und Holmgurte verbinden die Flügelwurzel mit der Spitze. Unter der oberen Flügelschale liegen die Versteifungen.
The model follows 49 rib stations per wing. This view looks through the flanged openings in the rib webs.|Das Modell bildet 49 Rippenpositionen pro Flügel ab. Hier blickst du durch die gebördelten Öffnungen der Rippenstege.
Each fence extends above and below the tip. The navigation lens and strobe sit at its leading edge.|Die Endplatten ragen über und unter die Flügelspitze. An ihrer Vorderkante sitzen das Positionslicht und das Blitzlicht.
The nacelle surrounds the fan and its bypass duct. In the motion study the service panels swing up to expose the engine.|Die Gondel umschließt den Fan und seinen Nebenstromkanal. In der Animation schwenken die Wartungsklappen nach oben und legen das Triebwerk frei.
Twenty-four swept blades make up the 2.95 m fan. The nose cone and low-pressure shaft turn together.|Der Fan hat 24 gepfeilte Schaufeln und einen Durchmesser von 2,95 m. Spinner und Niederdruckwelle drehen sich gemeinsam.
Concentric shafts let the three rotors turn at different speeds. The high-pressure rotor turns in the opposite direction.|Durch die ineinanderliegenden Wellen können die drei Rotoren mit unterschiedlichen Drehzahlen laufen. Der Hochdruckrotor dreht sich in Gegenrichtung.
Eight intermediate-pressure stages lead into six high-pressure stages. The fixed vanes separate successive rows of blades.|Auf acht Mitteldruckstufen folgen sechs Hochdruckstufen. Zwischen den Laufschaufelreihen sitzen feststehende Leitschaufeln.
The section cuts through the annular chamber, its perforated liner and the feed assemblies around the case.|Der Schnitt zeigt die ringförmige Brennkammer, ihre gelochte Innenwand und die Versorgungsleitungen am Gehäuse.
Five rows of turbine blades drive the fan through the innermost shaft. Toggle the low-pressure rotor to trace the connection.|Fünf Turbinenstufen treiben über die innerste Welle den Fan an. Blende den Niederdruckrotor ein, um die Verbindung zu verfolgen.
The screw drive changes the angle of the horizontal stabiliser. Its support assembly fits behind the pressure bulkhead.|Ein Spindelantrieb verstellt den Winkel der Höhenflosse. Sein Tragrahmen sitzt hinter dem Druckschott.
Remove the covers to see the spars and perforated ribs. The elevators are separate from the stabiliser box.|Unter den Abdeckungen liegen die Holme und die durchbrochenen Rippen. Die Höhenruder sind vom Kasten der Höhenflosse getrennt.
Part of the horizontal stabiliser houses a fuel tank used for trim. The cutaway shows the tank boundaries and internal baffles.|Ein Teil der Höhenflosse dient als Kraftstofftank zur Trimmung. Im Schnitt siehst du die Tankwände und die inneren Schwallbleche.
The PW980 sits inside the tail cone. Its exhaust runs aft behind the stabiliser and exits through the end of the fuselage.|Das PW980 sitzt im Heckkonus. Sein Abgasrohr verläuft hinter dem Höhenleitwerk bis zum Rumpfende.
The lower section has its own hinge line and actuators. Remove the fin skin to see how they sit against the rear spar.|Das untere Ruder hat eine eigene Scharnierachse und eigene Antriebe. Ohne die Außenhaut der Seitenflosse ist ihre Lage am hinteren Holm zu sehen.
The upper panel follows the sweep of the fin. Its separate hinge and tip fittings remain visible with the shell removed.|Das obere Ruder folgt der Pfeilung der Seitenflosse. Bei abgenommener Außenhaut sind seine Scharnierbeschläge und die Beschläge an der Spitze sichtbar.
`)

register(`
Cut skin|Aufgeschnittene Außenhaut
apex|Spitze
TITLES|Schriftzug
TYPE|Typenbezeichnung
REGISTRATION|Kennzeichen
STAR|Star Alliance
Windshield|Cockpitscheiben
bonded frames & inner reveal|Verklebte Rahmen und Innenlaibung
laminated panes|Verbundglasscheiben
fasteners and wiper linkage|Befestigungen und Wischergestänge
Polished rims and seals|Polierte Einfassungen und Dichtungen
Pressure panes|Druckscheiben
Forward crane|Vorderes Kranichlogo
Air data probes|Luftdatensonden
bonding strips|Potentialausgleichsstreifen
access panels|Wartungsklappen
plug door, latch & porthole|Stopfentür mit Riegel und Sichtfenster
Fixed portal, stops and sill|Fester Türrahmen, Anschläge und Schwelle
Forward crown and cheek rivets|Niete an Bugoberseite und Seitenwangen
Frame fasteners to FR #|Spantbefestigungen bis FR #
Tail cone and APU shroud rivets|Niete an Heckkonus und APU-Verkleidung
Lapped panel joints|Überlappende Blechstöße
Aperture surrounds and doublers|Einfassungen und Verstärkungsbleche
Freight portal and gaskets|Frachttürrahmen und Dichtungen
forward freight door|Vordere Frachttür
aft freight door|Hintere Frachttür
bulk access|Zugang zum Gepäckraum
One-piece cabin return|Einteiliger Kabinenabschluss
Window reveals|Fensterlaibungen
Shade pulls|Griffe der Fensterblenden
bustle, grips and reveal|Rutschengehäuse, Griffe und Laibung
Fixed inboard nose|Feste innere Flügelnase
Inboard glove|Innere Übergangsverkleidung
Outboard glove|Äußere Übergangsverkleidung
fixed wing upper cover|Oberschale des festen Flügels
fixed wing lower cover|Unterschale des festen Flügels
wing tip|Flügelspitze
Flap root|Klappenwurzel
Tip trailing edge|Hinterkante der Flügelspitze
Wingtip fence, nav lens & strobe|Flügelendplatte, Abdeckung des Positionslichts und Blitzlicht
Droop #|Kippnase #
Slat #|Vorflügel #
Inner flap|Innere Landeklappe
Mid flap|Mittlere Landeklappe
Outer flap|Äußere Landeklappe
Aileron #|Querruder #
Spoiler #|Störklappe #
Field, seams, tank lids & static wicks|Oberfläche, Fugen, Tankdeckel und Statikentlader
Movement caution|Warnmarkierung am Schwenkbereich
Slat torque tube, supports & couplings|Vorflügelwelle, Lagerböcke und Kupplungen
Droop # / Tracks and drives|Kippnase # / Schienen und Antriebe
Slat # / Tracks and drives|Vorflügel # / Schienen und Antriebe
Track beam, linkage and carriage|Führungsträger, Gestänge und Laufwagen
Flap track fairing|Verkleidung der Klappenführung
Spar webs & stiffeners|Holmstege und Versteifungen
Lower blade stringers|Untere Stegstringer
Top blade stringers|Obere Stegstringer
Rear spar conduits & clamps|Leitungen und Schellen am Hinterholm
Rib # / STA #|Rippe # / STA #
Transfer manifolds, ducts & clips|Verteiler, Leitungen und Halterungen
Feed # / scavenge bay|Speisetank # / Restkraftstoffsammler
Inner / scavenge bay|Innen / Restkraftstoffsammler
Mid / scavenge bay|Mitte / Restkraftstoffsammler
Outer / scavenge bay|Außen / Restkraftstoffsammler
Level transmitters & stand-offs|Füllstandgeber und Abstandhalter
hydraulic Y|Hydraulik Y
hydraulic G|Hydraulik G
Aileron # A|Querruder # A
Aileron # B|Querruder # B
Leading edge shells|Vorderkantenschalen
Forward shear webs|Vordere Schubstege
Trailing edge webs|Hinterkantenstege
Flap and aileron skeletons|Gerippe der Landeklappen und Querruder
Slat piccolo tubes and unions|Enteisungsrohre und Kupplungen der Vorflügel
Belly fairing|Rumpfbauchverkleidung
Pack outlets, saddle & door lines|Auslässe der Klimaanlagen, Auflager und Klappenfugen
Vertical stabiliser|Seitenflosse
Crane|Kranichlogo
Vertical|Seitenleitwerk
bonding joints, beacon & static wicks|Masseverbindungen, Warnleuchte und Statikentlader
Dorsal fillet|Übergang vom Rumpfrücken zur Seitenflosse
fin root|Fuß der Seitenflosse
Fixed tailplane|Höhenflosse
Outer elevator|Äußeres Höhenruder
Outboard cap|Äußere Endkappe
Hinge detailing & logo lamp|Scharnierdetails und Logobeleuchtung
Tailcone|Heckkonus
APU tailpipe and position light|APU-Abgasrohr und Positionslicht
Axle, oleo and folding drag stay|Achse, Federbein und klappbare Längsstrebe
curved aft doors, latches and rams|Gewölbte hintere Klappen, Riegel und Stellzylinder
Steering power and instrument harness|Lenkhydraulik und Instrumentenkabelbaum
Takeoff and turnoff lamps|Start- und Abrollscheinwerfer
Registration and panel data|Kennzeichen und Beschriftung
Tyre|Reifen
loaded|Belastet
Moulded legends|Geprägte Beschriftungen
Split rim|Geteilte Felge
flange and filler|Flansch und Füllventil
Bogie beam, axle assemblies and brake rods|Fahrwerksschwinge, Achsen und Bremsgestänge
Oleo|Federbein
stays, scissors and trim|Streben, Scheren und Trimmung
Brake lines and harnesses|Bremsleitungen und Kabelbäume
Parked gear doors|Fahrwerksklappen in Parkstellung
Carbon discs|Carbonbremsscheiben
fixed HID light cluster|Feste HID-Scheinwerfergruppe
`)

register(`
CAPT|Kapitän
F/O|Erster Offizier
OVHD|Dachkonsole
EXT LT / SIGNS|Außenbeleuchtung und Hinweisschilder
AIR / CAB PRESS|Luftversorgung und Kabinendruck
ELEC|Elektrik
FUEL|Kraftstoff
HYD|Hydraulik
GND HYD / MAINT|Bodenhydraulik und Wartung
ANTI ICE|Enteisung
EMER ELEC PWR|Notstromversorgung
FLT CTL|Flugsteuerung
APU / CARGO|APU und Frachtraum
APU FIRE|APU-Brandschutz
INT LT|Innenbeleuchtung
CARGO AIR COND|Frachtraumklimatisierung
CABIN|Kabine
RESET / C/B|Rückstellung und Schutzschalter
MIP carrier|Träger des Hauptinstrumentenbretts
avionics shelf|Avionikablage
Display controls|Anzeigensteuerung
Onboard Information System|Bordinformationssystem
four-engine primary indications|Hauptanzeigen der vier Triebwerke
Independent standby instrument system|Unabhängiges Reserveinstrumentensystem
Gear lever|Fahrwerkshebel
autobrake|Automatische Bremse
accumulator|Druckspeicher
Eyebrow|Instrumentenhaube
stitched anti-glare shroud|Genähter Blendschutz
speed, track, altitude and climb|Geschwindigkeit, Kurs, Höhe und Steigrate
electronic flight instrument system|Elektronisches Fluginstrumentensystem
Centre console|Mittelkonsole
side cheeks & footwell|Seitenwangen und Fußraum
Left MFD|Linkes MFD
active route|Aktive Route
System display|Systemanzeige
doors and oxygen|Türen und Sauerstoff
Right MFD|Rechtes MFD
fuel prediction|Kraftstoffprognose
Left keyboard and cursor control unit|Linke Tastatur und Cursorsteuerung
Left RMP|Linkes Funkbedienteil
transceivers and interphone|Funkgeräte und Bordsprechanlage
Right keyboard and cursor control unit|Rechte Tastatur und Cursorsteuerung
Right RMP|Rechtes Funkbedienteil
Masters|Hauptschalter
engine start|Triebwerksstart
system selection|Systemauswahl
Surveillance|Überwachung
weather|Wetter
trims|Trimmregler
Speedbrake gate|Hebelkulisse der Störklappen
Flap gate|Hebelkulisse der Landeklappen
Parking brake|Parkbremse
trim|Trimmung
cockpit door|Cockpittür
ACARS thermal printer and service covers|ACARS-Thermodrucker und Wartungsabdeckungen
scalloped gate|Rastkulisse
Thrust lever #|Schubhebel #
reverser & disconnect|Schubumkehr und Abschalttaste
Overhead bridge and undertray|Träger und Unterwanne der Dachkonsole
Engine fire pushbuttons|Brandtaster der Triebwerke
latched guards|Verriegelte Schutzkappen
Dome|Deckenleuchte
overhead reading lamp and horn|Deckenleselampe und Signalhorn
Third radio management panel|Drittes Funkbedienteil
floor runners & cradle|Bodenschienen und Sitzgestell
fluted seat pan and thigh supports|Profilierte Sitzschale und Oberschenkelauflagen
recline frame, life vest enclosure|Neigegestell und Schwimmwestenfach
lumbar support and stitched shoulder bolsters|Lendenstütze und gesteppte Schulterpolster
adjustable head restraint|Verstellbare Kopfstütze
harness retractors and lap belts|Gurtaufroller und Beckengurte
outboard arm support|Äußere Armauflage
inboard arm support|Innere Armauflage
lower instrument bay and footrest|Unteres Instrumentenfach und Fußstütze
pedal L|Linkes Pedal
pedal R|Rechtes Pedal
rudder travel adjustment crank|Kurbel zur Einstellung der Seitenruderpedale
side console & chart compartment|Seitenkonsole und Kartenfach
priority sidestick, boot and pedestal|Sidestick mit Vorrangtaster, Manschette und Sockel
steering tiller|Lenkhandrad
vents, interphone & cup well|Luftdüsen, Bordsprechanlage und Becherhalter
Forward pressure shell return|Vorderer Abschluss der Druckkabine
Carpet and structural floor|Teppich und tragender Boden
Cowl|Abdeckung
demister slots and risers|Scheibenbelüftung und Steigleitungen
Centre post|Mittelpfosten
visual alignment targets|Marken zur Einstellung der Augenhöhe
Crown header and overhead console returns|Deckenquerträger und Einfassung der Dachkonsole
Flight deck bulkhead and acoustic barrier|Cockpitschott und Schallschutz
Door|Tür
kick plate, deadbolt, viewer and crash bar|Trittblech, Riegel, Türspion und Panikstange
Aft trim|Hintere Verkleidung
emergency hatch lining and recessed lamp|Verkleidung des Notausstiegs und Einbauleuchte
Equipment storage|Gerätestauraum
Flat lockers|Flache Schließfächer
Observer station|Beobachterplatz
Blade aerials, SATCOM, Wi-Fi fairing, strobes & sensors|Blattantennen, SATCOM, WLAN-Verkleidung, Blitzleuchten und Sensoren
Locator|Sitzschild
`)

register(`
Carved underside fire barrier|Angepasste Brandschutzschicht an der Unterseite
Carved floor plates with integral finish|Passgenaue Bodenplatten mit Belag
Tracks, thresholds & luminous path strips|Schienen, Schwellen und leuchtende Fluchtwegstreifen
Lower air returns & sills|Untere Abluftöffnungen und Schwellen
Expansion joints between liners|Dehnfugen zwischen Verkleidungsteilen
Side stowage cabinets|Seitliche Staufächer
Hinged lids, pulls & inlays|Klappdeckel, Griffe und Einlagen
Tread lights and riser returns|Stufenbeleuchtung und Setzstufenabschlüsse
Straight stair, handrails and stringers|Gerade Treppe mit Handläufen und Wangen
Cove canopy, lamps and guide lights|Deckenvoute mit Leuchten und Orientierungslichtern
Hatch surrounds, step markings and trim|Lukeneinfassungen, Stufenmarkierungen und Zierleisten
First Class stair landing & literature cabinet|Treppenabsatz der First Class mit Zeitschriftenregal
Radiused stair & handrails|Geschwungene Treppe und Handläufe
Balustrade, newel & soffit|Geländer, Antrittspfosten und Treppenuntersicht
Tread light clusters|Stufenleuchten
Flight deck approach|Zugang zum Cockpit
graded steps, entry & status panel|Stufen, Eingang und Statusanzeige
Raised flight deck entrance header|Erhöhter Türsturz am Cockpiteingang
Lower crew rest vestibule|Vorraum des unteren Crew-Ruhebereichs
Crew rest door|Tür zum Crew-Ruhebereich
Fitted monument|Einbaumodul
Lower #|Unterschrank #
Meal trolley|Speisewagen
Cold locker|Kühlfach
Upper #|Oberschrank #
Control|Bedienfeld
Convection|Heißluftofen
Beverage|Getränke
Wash|Spülbereich
Convection standby|Heißluftofen in Bereitschaft
Drawers|Schubladen
Preparation|Vorbereitung
China|Geschirr
Linen|Wäsche
Floor pan|Bodenwanne
Side panels|Seitenwände
Rear panel|Rückwand
Headliner|Deckenverkleidung
Portal|Türrahmen
Vacuum unit|Vakuumtoilette
Divider|Trennwand
Stair returns|Treppenabschlüsse
Dressing room|Umkleide
Rose vanity|Waschtisch mit Rose
Window sill|Fensterbank
Ceiling & curved outboard panels|Decke und gewölbte Außenverkleidungen
Ceiling mouldings|Deckenprofile
Cross-aisle lamps and signs|Leuchten und Schilder im Quergang
Services #|Serviceeinheit #
Scalloped bins #|Gewölbte Gepäckfächer #
Row markers #|Reihennummern #
Stay arms & carry-ons|Haltearme und Handgepäck
Lid #|Klappe #
open|Offen
Sculpted pelmets, call keys & reading lamps|Geformte Blenden, Ruftasten und Leselampen
Closets, end walls & relief insignia|Schränke, Abschlusswände und erhabene Embleme
Crew handsets, coiled cords & grab rails|Bordtelefone, Spiralkabel und Haltegriffe
Bulkhead monitors|Monitore an der Trennwand
Gathered cabin dividers|Geraffte Kabinenvorhänge
Attendant station #|Platz der Kabinenbesatzung #
Forward screen #A|Vorderer Bildschirm #A
Forward screen #C|Vorderer Bildschirm #C
Forward screen #D|Vorderer Bildschirm #D
Forward screen #K|Vorderer Bildschirm #K
Forward screen #H|Vorderer Bildschirm #H
Forward screen #G|Vorderer Bildschirm #G
carpeting, end returns, lockers & interphone|Teppichboden, Abschlüsse, Schränke und Bordtelefon
main deck companionway & tubular rails|Aufgang zum Hauptdeck und Rohrgeländer
washroom, recessed sliding door & vanity|Waschraum mit versenkter Schiebetür und Waschtisch
Berth #|Koje #
formed module|Geformtes Modul
linen & restraint|Bettwäsche und Rückhaltegurt
lift-off ceiling, grilles and escape panel|Abnehmbare Decke, Gitter und Notausstieg
floor trusses, keel pipes & clips|Bodenfachwerk, Leitungen am Kiel und Halterungen
deck plates|Bodenplatten
`)

register(`
roller channel|Rollenbahn
power drive|Antriebsrolle
swivel ball deck|Kugelmatte
sill locks, latches & guide rails|Schwellenverriegelungen, Riegel und Führungsschienen
port impact panels|Linke Prallschutzplatten
starboard impact panels|Rechte Prallschutzplatten
loading sill, rollers and doorway returns|Ladeschwelle, Rollen und Türlaibungen
bulkhead & corner rails|Schott und Eckschienen
inner cargo door fittings|Innenbeschläge der Frachttür
overhead lighting trays & access panels|Deckenleuchten und Wartungsklappen
consignment ticket & stencil|Frachtetikett und Schablonenbeschriftung
strapped consolidation pallet|Verzurrte Sammelfrachtpalette
threshold & hatch returns|Schwelle und Lukeneinfassungen
tagged hard-sided baggage|Hartschalenkoffer mit Gepäckanhängern
nylon webbing & perimeter eyes|Nylongurte und umlaufende Ösen
dielectric shell edge strips|Randstreifen der dielektrischen Schale
stepped rebate, seal & collar bushings|Stufenfalz, Dichtung und Bundbuchsen
sloped front wall, pressed returns and lower cover|Geneigte Vorderwand, gepresste Abkantungen und untere Abdeckung
weather array pedestal and cast yoke|Sockel und gegossene Gabel der Wetterradarantenne
scalloped ivory weather array|Elfenbeinfarbene Wetterradarantenne mit gewelltem Rand
flight floor crossmembers and deck step|Querträger des Cockpitbodens und Deckstufe
rolled frames and knees|Gewalzte Spanten und Winkelstützen
frame fasteners|Spantbefestigungen
conformal longitudinal channels|Konturangepasste Längsprofile
chamfered well roof, liner webs and bearing pads|Abgeschrägte Schachtdecke, Verkleidungsstege und Auflager
centre bridge panels and spacers|Mittlere Brückenplatten und Abstandhalter
rack, trays & braces|Geräteträger, Einschübe und Streben
slide-in electronics|Elektronikeinschübe
data plates & grille screens|Typenschilder und Schutzgitter
woven harnesses, clips and branch looms|Umflochtene Kabelbäume, Schellen und Abzweige
circulation trunks, sleeves and in-line canisters|Umluftkanäle, Muffen und Filtergehäuse
footboards, pads and bracing|Trittbretter, Auflagen und Verstrebungen
`)

register(`
Perforated centre box, beams & shear ties|Durchbrochener Mittelkasten, Träger und Schubverbinder
Aft pivot shaft, bearing races & fork supports|Hintere Schwenkachse, Lagerringe und Gabelstützen
Ball screw, trunnion, drive units & upper gimbal|Kugelgewindetrieb, Lagerzapfen, Antriebe und obere Kardanaufhängung
Feedback rods, flexible services & bearing hardware|Rückführgestänge, flexible Leitungen und Lagerteile
Gearbox, drive pads & oil sump|Getriebe, Anbauflächen und Ölsumpf
LH generator & feeders|Linker Generator und Zuleitungen
RH generator & feeders|Rechter Generator und Zuleitungen
Inlet plenum & centrifugal compressor|Einlasskammer und Radialverdichter
Service loops, gearbox sensors & supply bundles|Leitungsschlaufen, Getriebesensoren und Versorgungsbündel
Lockwire & blanket retaining tabs|Sicherungsdraht und Haltelaschen der Isoliermatten
Oil fill cap, filter & graduated sight glass|Öleinfülldeckel, Filter und Schauglas mit Skala
Quilted turbine lagging & muffler jackets|Gesteppte Turbinenisolierung und Schalldämpferhüllen
Expansion joint, exhaust silencer & nozzle adaptor|Kompensator, Abgasschalldämpfer und Düsenadapter
Oil cooler, fins & return lines|Ölkühler, Lamellen und Rücklaufleitungen
Pump stack, scavenge manifold & instrument looms|Pumpenblock, Rückförderverteiler und Instrumentenkabelbäume
Starboard air inlet, actuator & transition duct|Rechter Lufteinlass, Stellantrieb und Übergangskanal
Ejector cooling ducts & saddle|Kühlluftkanäle und Auflager des Ejektors
Pneumatics|Pneumatik
Bleed valve & insulated trunk to pressure shell|Zapfluftventil und isolierter Kanal zur Druckkabine
FR#–# frames, HTP opening & hat stringers|Spanten FR#–#, Ausschnitt der Höhenflosse und Hutprofile
Frame clips & flush hardware|Spantwinkel und bündige Befestigungen
Stitched acoustic blankets|Gesteppte Schalldämmmatten
Cone ribs, hinge rails & door reinforcement|Konusrippen, Scharnierschienen und Klappenverstärkung
Fire-resistant lining & access leaves|Feuerfeste Auskleidung und Wartungsklappen
FR# / FR# stepped firewall returns|FR# / FR# Abgestufte Brandschottabschlüsse
Cable ladders, feeder bundles & hydraulic pipes|Kabelleitern, Versorgungsbündel und Hydraulikrohre
Service junctions, terminals & strain relief|Verteiler, Klemmen und Zugentlastung
Stabiliser jamb shoes & fin spar cleats|Auflager der Höhenflosse und Anschlusswinkel des Seitenflossenholms
Insulation fasteners & supply-line saddles|Dämmstoffhalter und Leitungssättel
Upper hangers, clevises & vibration mounts|Obere Aufhängungen, Gabelköpfe und Schwingungsdämpfer
Extinguisher sphere, retaining bands & discharge line|Kugelförmiger Löschmittelbehälter, Spannbänder und Löschleitung
Flush APU access lines, latches & stencils|Fugen, Riegel und Beschriftungen der APU-Wartungsklappen
Rolled stringers, # runs|Gewalzte Stringer, # Stränge
Machined window rings and door surrounds|Gefräste Fensterringe und Türrahmen
Flight deck FR # / STA #|Cockpit FR # / STA #
Flight deck FR #A / STA #|Cockpit FR #A / STA #
Forehead stringers and glazing relief|Stringer über dem Cockpit und Scheibenaussparungen
Floor beams and shear clips|Bodenquerträger und Schubwinkel
Front stair sill|Schwelle der vorderen Treppe
Attachment clips|Befestigungswinkel
Dished aft pressure bulkhead|Gewölbtes hinteres Druckschott
`)

register(`
Potable water|Trinkwasser
Supply rails and common manifold|Versorgungsleitungen und gemeinsamer Verteiler
Main wastewater|Abwasser vom Hauptdeck
Upper wastewater|Abwasser vom Oberdeck
Aft tank racks & collectors|Hintere Tankgestelle und Sammelleitungen
Upper forward|Oben vorn
Eleven external I beams|Elf außenliegende Doppel-T-Träger
Stiffened skin|Versteifte Außenhaut
Upper aft|Oben hinten
Lower forward|Unten vorn
Lower aft|Unten hinten
Access door & debris shield|Zugangsklappe und Fremdkörperschutz
FR# front|FR# vorn
CFRP shear web|CFK-Schubsteg
Angles, caps & vertical fittings|Winkel, Gurte und senkrechte Beschläge
FR# centre|FR# mittig
FR# rear|FR# hinten
Rib #|Rippe #
# rods, clevises & pins|# Stäbe, Gabelköpfe und Bolzen
Rib web, butt strap & cruciform joint|Rippensteg, Stoßlasche und Kreuzverbindung
Fwd|Vorn
Lower deck end frame|Endspant des Unterdecks
Aft|Hinten
Tapered crossheads|Konisch zulaufende Querhäupter
Joint pads & spar gussets|Verbindungsplatten und Holmknotenbleche
End frame|Endspant
Diagonal clips & identification|Diagonalwinkel und Kennzeichnung
Condenser matrix & fan|Kondensatorblock und Lüfter
Ram scoop transitions & branches|Übergänge und Abzweige der Staulufteinlässe
Compressor, evaporator & receiver|Kompressor, Verdampfer und Sammler
Discharge, return & equalisation lines|Druck-, Rücklauf- und Ausgleichsleitungen
Suspension channels, links & isolation mounts|Aufhängeprofile, Streben und Dämpferlager
Twin pumps and accumulator|Doppelpumpe und Druckspeicher
Valves and controller|Ventile und Steuergerät
Ventilation risers & insulated mains|Lüftungssteigrohre und isolierte Hauptleitungen
Coolant lines & crossover manifolds|Kühlmittelleitungen und Querverteiler
Laced control looms, plugs & P-clips|Abgebundene Steuerkabelbäume, Stecker und P-Schellen
Duct clamps, receiver elbows & line unions|Kanalschellen, Sammlerbögen und Rohrverschraubungen
Coolant service heads & panel fittings|Kühlmittelanschlüsse und Armaturen am Wartungsfeld
Condenser|Kondensator
Fan outlet stabilisers|Leitgitter am Lüfterauslass
Insulated saddles & aft collector mounts|Isolierte Auflager und hintere Sammlerhalterungen
Dual heat exchangers & headers|Zwei Wärmetauscher mit Sammelrohren
Paired air cycle machines|Zwei Luftturbinen-Kühlaggregate
Condenser & water separator|Kondensator und Wasserabscheider
Bypass, bellows & pneumatic valves|Bypass, Faltenbälge und Pneumatikventile
Cradle, transducers & braided leads|Tragrahmen, Messwandler und umflochtene Leitungen
Pressure arch, end webs and foredeck|Druckgewölbe, Abschlussstege und vorderer Boden
Return flanges, sill seals and dome lamps|Randflansche, Schwellendichtungen und Deckenleuchten
Pintle frame, split bearings and diagonal feet|Lagerrahmen, geteilte Lager und diagonale Stützfüße
Drag brace, upper yoke and downlock springs|Längsstrebe, obere Gabel und Federn der Ausfahrverriegelung
Door backs|Innenseiten der Klappen
inner and outer ribwork|Innere und äußere Verrippung
Inner, centre and outer jacks|Innere, mittlere und äußere Stellzylinder
hook lock|Hakenverriegelung
Manifold, tube combs, crossing lines and loom|Verteiler, Rohrhalter, Kreuzleitungen und Kabelbaum
Shoulder lines, terminal banks and drain clips|Seitliche Leitungen, Klemmleisten und Ablaufhalter
Trunnion boxes|Lagerkästen
front and rear webs|Vordere und hintere Stege
Trunnion bearing saddles and sidestay feet|Lagersättel und Füße der Seitenstreben
Wheel pocket|Radmulde
closed root contour|Geschlossene Wurzelkontur
main leaf stiffeners|Versteifungen der Hauptklappe
Main door jack, latches and hydraulic feed|Hauptklappenzylinder, Riegel und Hydraulikzufuhr
Retraction cylinder and spar lines|Einziehzylinder und Holmleitungen
Inspection covers, return tubes and stay fittings|Inspektionsdeckel, Rücklaufrohre und Strebenbeschläge
`)

register(`
Fin|Seitenflosse
Front spar & caps|Vorderholm und Gurte
Rear spar & caps|Hinterholm und Gurte
Box ribs, flared holes & baffles|Kastenrippen, gebördelte Öffnungen und Schwallbleche
Spar posts & shear fasteners|Holmpfosten und Schubbolzen
Leading edge formers|Formspanten der Vorderkante
Trailing edge support ribs|Stützrippen der Hinterkante
Far|Abgewandte Seite
Hat stringers|Hutprofile
Near|Zugewandte Seite
Nose spar|Nasenholm
Aft spar|Hinterholm
Ribs & end plates|Rippen und Endplatten
Bond rails & trailing closure|Verbindungsschienen und Hinterkantenabschluss
Hinge forks & knuckles|Scharniergabeln und Gelenkstücke
Hinge horns & pivot bearings|Ruderhörner und Drehlager
Lower rudder EBHA #|Unteres Seitenruder EBHA #
Upper rudder EBHA #|Oberes Seitenruder EBHA #
Control lines & couplings|Steuerleitungen und Kupplungen
Lower|Unten
Root shoes & shear lugs|Wurzelbeschläge und Schublaschen
Lower cover|Unterschale
Upper cover|Oberschale
Vent surge bay|Entlüftungs- und Überlaufkammer
Transfer pipes, pump & quantity probes|Umfüllleitungen, Pumpe und Füllstandsonden
Baffle doors, bonding jumpers & seals|Klappen der Schwallbleche, Massebänder und Dichtungen
Relief valve & flame arrestor|Überdruckventil und Flammensperre
Inner elevator EHA #|Inneres Höhenruder EHA #
Inner elevator Servo #|Inneres Höhenruder Servo #
Outer elevator EHA #|Äußeres Höhenruder EHA #
Outer elevator Servo #|Äußeres Höhenruder Servo #
Pilot rooms|Pilotenruheräume
passage, doors and shoulder lining|Durchgang, Türen und Seitenverkleidung
crown vault and high shelf|Deckengewölbe und obere Ablage
Crown access|Zugang zum Rumpfscheitel
hinged hatch and telescoping steps|Klappbare Luke und Teleskoptreppe
Low|Unten
mattress, belt and bedding|Matratze, Gurt und Bettzeug
reading lamp, call strip, seat and rack|Leselampe, Ruftastenleiste, Sitz und Ablage
High|Oben
vacuum unit|Vakuumtoilette
basin, towel bin and mirror|Waschbecken, Handtuchbehälter und Spiegel
return and lockers|Abschluss und Schränke
shelves, ducts and forty line units|Regale, Kanäle und vierzig Austauschgeräte
engraved inventory tags|Gravierte Inventarschilder
Zone #|Zone #
Ducts and takeoffs|Luftkanäle und Abzweige
Harness, loom clips and distribution boxes|Kabelbaum, Halter und Verteilerkästen
Cabin outlets|Luftauslässe in der Kabine
Wing junction fairing and thermal shield|Verkleidung des Flügelanschlusses und Hitzeschild
Fasteners, hinges and joints|Befestigungen, Scharniere und Fugen
`)

register(`
E# # Intake|E# # Einlauf
anti-ice lip and acoustic panels|Beheizte Einlauflippe und Schalldämmplatten
E# # Fan cowls|E# # Fanverkleidungen
seams and latch set|Fugen und Verschlüsse
E# # Latches|E# # Verschlüsse
drains|Abläufe
NACA vents|NACA-Lufteinlässe
E# # Danger lines|E# # Gefahrenmarkierungen
servicing legends|Wartungshinweise
E# Inboard vortex chine|E# Inneres Wirbelblech
# Bypass duct|# Nebenstromkanal
thrust links|Schubstreben
# Core fairing and primary nozzle|# Kerntriebwerksverkleidung und Primärdüse
# Exhaust plug|# Düsenkonus
tapered tail cone|Zulaufender Heckkonus
E# #a Cowl rails|E# #a Verkleidungsschienen
containment bands and shields|Berstschutzbänder und Schutzbleche
E# #b Oil tank|E# #b Öltank
cap, level and scavenge filter|Verschluss, Füllstand und Rücklauffilter
E# #c Heat exchangers|E# #c Wärmetauscher
LP filter and VFG cooler|Niederdruckfilter und VFG-Kühler
E# #d Electronic engine control|E# #d Elektronische Triebwerkssteuerung
channels A and B|Kanäle A und B
E# #e Module #|E# #e Modul #
external gearcase and hangers|Äußeres Getriebegehäuse und Aufhängungen
E# #f Starter|E# #f Anlasser
alternator, pumps, HMU and generator|Wechselstrommaschine, Pumpen, HMU und Generator
E# #g Braided harness|E# #g Umflochtener Kabelbaum
saddles and breakouts|Auflager und Abzweige
E# #h Starter duct|E# #h Anlasserluftleitung
fuel, hydraulic and oil lines|Kraftstoff-, Hydraulik- und Ölleitungen
E# #i External pipework|E# #i Äußere Rohrleitungen
senders and manifold|Geber und Verteiler
E# #j Lower heat shields|E# #j Untere Hitzeschilde
quilted panels|Gesteppte Isolierplatten
# swept titanium airfoils|# gepfeilte Titanschaufeln
lightning cap and helical paint|Blitzschutzkappe und Spirallackierung
Load disc and spinner support|Tragscheibe und Spinnerhalterung
Doubler rings and containment wraps|Verstärkungsringe und Berstschutzwicklungen
Annular bypass lip|Ringförmige Nebenstromlippe
Bypass splitter sector|Segment des Nebenstromteilers
Outlet guide vanes|Austrittsleitschaufeln
Fan frame struts|Streben des Fanrahmens
Long shaft|Lange Welle
Intermediate quill|Mittlere Hohlwelle
Outer quill|Äußere Hohlwelle
Conical disc drives|Konische Scheibenantriebe
Forward roller|Vorderes Rollenlager
Location race|Laufbahn des Festlagers
Turbine roller|Turbinenrollenlager
Tail roller|Hinteres Rollenlager
Seal lands, retainer lips and fasteners|Dichtflächen, Haltelippen und Befestigungen
Accessory take-off gear|Abtriebsrad des Hilfsgerätegetriebes
Transfer shaft and feet|Übertragungswelle und Lagerfüße
Plug mounting face|Montagefläche des Düsenkonus
Variable inlet vanes|Verstellbare Eintrittsleitschaufeln
Unison bands|Verstellringe
Vane spindles, clevises and nuts|Schaufelachsen, Gabelköpfe und Muttern
Alignment beam and actuator|Ausrichtträger und Stellantrieb
Disc, dovetails and seal lands|Scheibe, Schwalbenschwanznuten und Dichtflächen
Rotor blades|Laufschaufeln
Guide vanes|Leitschaufeln
Double wall and split flanges|Doppelwand und geteilte Flansche
Diffuser, casing and end flanges|Diffusor, Gehäuse und Endflansche
Inner tiled liner|Innere Kachelauskleidung
Outer tiled liner|Äußere Kachelauskleidung
Twenty swirl cups, ferrules and domes|Zwanzig Drallerzeuger, Hülsen und Hauben
Twin manifolds and heat sleeves|Zwei Verteiler und Hitzeschutzmanschetten
Ceramic fittings and braided conduits|Keramikbeschläge und umflochtene Leitungen
Flexible looms, fittings and fire sleeves|Flexible Kabelbäume, Beschläge und Brandschutzschläuche
E# # Inboard only|E# # Nur innere Triebwerke
reverser cascades and ram tracks|Umlenkgitter der Schubumkehr und Zylinderführungen
`)

register(`
LH Radial tyre|Radialreifen links
LH Sidewall legends|Seitenwandbeschriftung links
LH Split rim and filler|Geteilte Felge und Füllventil links
RH Radial tyre|Radialreifen rechts
RH Sidewall legends|Seitenwandbeschriftung rechts
RH Split rim and filler|Geteilte Felge und Füllventil rechts
Oleo, axle, scissors and steering block|Federbein, Achse, Schere und Lenkblock
Steering looms, light feeds and saddles|Lenkkabelbäume, Lichtleitungen und Halterungen
Steering disconnect placards|Hinweisschilder zur Lenktrennung
Main fitting and aft trunnion|Hauptbeschlag und hinterer Lagerzapfen
Folded dragstay, lock links and return springs|Eingeklappte Längsstrebe, Sperrgestänge und Rückholfedern
Push ram and hydraulic union|Druckzylinder und Hydraulikanschluss
Uplock|Einfahrverriegelung
roller, hook and twin sensor leads|Rolle, Haken und zwei Sensorleitungen
Door LH|Linke Klappe
forward leaf and compression seal|Vorderes Klappenblatt und Druckdichtung
aft leaf and compression seal|Hinteres Klappenblatt und Druckdichtung
MK registration|Kennzeichen MK
Door RH|Rechte Klappe
Door hinges and closing mechanisms|Klappenscharniere und Schließmechanismen
Sill LH|Linke Schwelle
returned longitudinal channels|Längsprofile mit umgelegtem Rand
wheel recess angle|Winkelprofil der Radmulde
Sill RH|Rechte Schwelle
Ram, seals, lower journal and torque fold|Zylinder, Dichtungen, unterer Lagerzapfen und Gelenkschere
Folded stay and jack attachments|Eingeklappte Strebe und Zylinderbefestigungen
Brake flexibles, fittings and retraction lines|Bremsschläuche, Beschläge und Einziehleitungen
Pocket|Radmulde
Liners, saddles, ribs and manifolds|Verkleidungen, Auflager, Rippen und Verteiler
Inspection plates|Inspektionsdeckel
Contoured faces, locks and sealant|Geformte Oberflächen, Verriegelungen und Dichtmasse
Inner reinforcing and hinge links|Innere Verstärkungen und Scharnierlenker
Axle beam, torque pins and brakes|Achsträger, Drehmomentbolzen und Bremsen
unloaded|Unbelastet
LP fan|Niederdruckfan
Spinner|Spinner
Fan|Fan
Flow splitter|Strömungsteiler
Inspection|Inspektion
Bypass|Nebenstrom
Front bearing housing|Vorderes Lagergehäuse
Sumps|Ölsümpfe
Intermediate casing|Zwischengehäuse
Accessory drive|Hilfsgeräteantrieb
Lower accessory drive|Unterer Hilfsgeräteantrieb
Starter, generators and pumps|Anlasser, Generatoren und Pumpen
Tail bearing housing|Hinteres Lagergehäuse
Tail flange|Hinterer Flansch
IP compressor|Mitteldruckverdichter
HP compressor|Hochdruckverdichter
HP turbine|Hochdruckturbine
IP turbine|Mitteldruckturbine
LP turbine|Niederdruckturbine
Annulus|Ringraum
Core|Kerntriebwerk
Cast lower forks and drag bearing|Gegossene untere Gabeln und Längslager
Pintle blocks and split forward bearings|Lagerböcke und geteilte vordere Lager
Dragstay|Längsstrebe
splayed upper arms|Gespreizte Oberarme
lower fork|Untere Gabel
Lockstay|Verriegelungsstrebe
return springs|Rückholfedern
fork and latch|Gabel und Riegel
Lock release|Entriegelung
barrel|Zylinderrohr
intermediate sleeve|Zwischenhülse
polished slider|Poliertes Gleitrohr
Pressure line and cylinder clevis|Druckleitung und Zylindergabel
Push ram|Druckzylinder
bell crank|Winkelhebel
Push-to-retract|Einziehen durch Ausdrücken
Axle|Achse
rolling keeper|Rollenhalter
Brake and tachometer branches|Abzweige für Bremsen und Drehzahlmesser
Main fitting, gland and cardan ears|Hauptbeschlag, Dichtbuchse und Kardanaugen
Chrome ram, boots and lower clevis|Verchromter Kolben, Manschetten und unterer Gabelkopf
Normal and alternate brake circuits|Normal- und Ersatzbremskreis
Braided return loops|Umflochtene Rücklaufschläuche
Lower sidestay|Untere Seitenstrebe
Upper sidestay|Obere Seitenstrebe
Toggle foot|Unterer Kniehebel
Toggle head|Oberer Kniehebel
Slave foot|Unterer Mitnehmer
Slave head|Oberer Mitnehmer
Torque foot|Unterer Scherenarm
Torque head|Oberer Scherenarm
Downlock #|Ausfahrverriegelung #
Spring|Feder
Retract|Einziehen
Cylinder|Zylinder
Piston|Kolben
Trim|Trimmung
Pintle saddles and upper cardan pins|Lagersättel und obere Kardanbolzen
Steering yoke, locks and axle loops|Lenkgabel, Riegel und Leitungsschlaufen an der Achse
Split pintle bearings and web doublers|Geteilte Zapfenlager und Stegverstärkungen
Folding pintle frame and outer cylinder|Klappbarer Lagerrahmen und Außenzylinder
Pintle inspection plates|Inspektionsdeckel der Lagerzapfen
Lower forging, chrome and service loops|Unteres Schmiedeteil, Chromflächen und Leitungsschlaufen
Slave link journal|Lagerzapfen des Mitnehmers
Torque link -#|Scherenarm -#
Torque fork -#|Scherengabel -#
Torque link #|Scherenarm #
Torque fork #|Scherengabel #
Slave link -#|Mitnehmer -#
Slave fork -#|Mitnehmergabel -#
Slave link #|Mitnehmer #
Slave fork #|Mitnehmergabel #
Drag stay upper yoke|Obere Gabel der Längsstrebe
Lower dragstay -#|Untere Längsstrebe -#
Upper dragstay -#|Obere Längsstrebe -#
Lower dragstay #|Untere Längsstrebe #
Upper dragstay #|Obere Längsstrebe #
Dragstay crosshead|Querhaupt der Längsstrebe
Retraction jack|Einziehzylinder
Retraction jack clevises|Gabelköpfe des Einziehzylinders
Bogie pitch cylinder|Neigungszylinder der Fahrwerksschwinge
Leg saddle and return plates|Federbeinauflager und Abschlussplatten
Saddle collar and swivel|Sattelring und Drehgelenk
clearance marking|Abstandsmarkierung
Forward|Vorn
contoured laminate and ribs|Formlaminat und Rippen
paired swing arms|Zwei Schwenkarme
cylinder|Zylinder
rod|Stange
Sills|Schwellen
actuator plate|Montageplatte des Stellantriebs
jack and carrier shoes|Stellzylinder und Tragschuhe
aft hinges and ram supports|Hintere Scharniere und Zylinderstützen
flush skin and longitudinal flutes|Bündige Außenhaut und Längssicken
Auxiliary|Hilfsklappe
rolled chine and straps|Gewalzte Kante und Laschen
inspection plates|Inspektionsdeckel
Main jack|Hauptzylinder
drag links and forged knuckles|Zugstangen und geschmiedete Gelenkstücke
header, manifolds and fixed forks|Sammelrohr, Verteiler und feste Gabeln
Outer|Außen
centre link jaws|Gabeln des Mittellenkers
Centre|Mitte
hinge barrels|Scharnierhülsen
Centre link|Mittellenker
Inner|Innen
flanged diaphragms|Geflanschte Trennbleche
arched door and leg throat|Gewölbte Klappe und Federbeinausschnitt
drag-stay return|Abschluss der Längsstrebe
component placards|Bauteilschilder
Inner stay #|Innere Strebe #
Inner jack|Innerer Stellzylinder
forged carrier feet|Geschmiedete Trägerfüße
Outer stay #|Äußere Strebe #
main jack shoe|Auflager des Hauptzylinders
Outer jack|Äußerer Stellzylinder
jack frames and returned liner|Zylinderrahmen und abgekantete Verkleidung
Port aft fasteners|Hintere Befestigungen links
Port Upper frames|Obere Spanten links
Port Upper lining|Obere Verkleidung links
Port fixed panel marks|Markierungen der festen Verkleidung links
Starboard aft fasteners|Hintere Befestigungen rechts
Starboard Upper frames|Obere Spanten rechts
Starboard Upper lining|Obere Verkleidung rechts
Starboard fixed panel marks|Markierungen der festen Verkleidung rechts
Tailcone, exhaust & position light|Heckkonus, Abgasrohr und Positionslicht
Intake shell and transition|Einlaufschale und Übergang
Work lights & protective cage|Arbeitsleuchten und Schutzkorb
Framed aperture|Eingefasste Öffnung
Pressure panel & slotted catches|Druckplatte und geschlitzte Riegel
#BL outer face|#BL Außenfläche
Painted outer face|Lackierte Außenfläche
Skin splice|Außenhautstoß
Cone joints|Konusfugen
Aperture, returns & seat seals|Öffnung, Einfassungen und Sitzdichtungen
Scarfed edges & centre sill|Angeschrägte Kanten und mittlere Schwelle
Frame caps & five stringers|Spantgurte und fünf Stringer
Embossed heat shields|Geprägte Hitzeschilde
Four hinge forks & cross pins|Vier Scharniergabeln und Querbolzen
Knuckles & frame shoes|Gelenkstücke und Spantschuhe
Fwd stay|Vordere Strebe
Sleeve|Hülse
Chrome rod|Verchromte Kolbenstange
Aft stay|Hintere Strebe
Stay bulkhead clevises|Gabelköpfe der Streben am Schott
Stay straps & ball lugs|Strebenlaschen und Kugelaugen
Hook # and cheeks|Haken # und Seitenwangen
Flush pin catches & identifiers|Bündige Bolzenverschlüsse und Kennzeichnungen
Pin housings & four hooks|Bolzengehäuse und vier Haken
`)

register(`
Pin housings & four keepers|Bolzengehäuse und vier Gegenhalter
Scupper, drain shoe & bellows|Ablauf, Ablaufstutzen und Faltenbalg
Intake face|Einlassfläche
Cone joint|Konusfuge
Electric ram|Elektrischer Stellzylinder
Gutter, fence, throat & grille|Rinne, Leitblech, Engstelle und Gitter
Flap lining & lug|Klappenverkleidung und Lasche
Nose|Bug
fixed hull|Feste Rumpfschale
fixed probes and panel markings|Fest montierte Sonden und Verkleidungsmarkierungen
continuous sill and captured perimeter seals|Umlaufender Rahmen mit eingefassten Randdichtungen
# recessed seats and sill hardware|# vertiefte Aufnahmen und Rahmenbeschläge
upper front wall and pressed returns|Obere Vorderwand und gepresste Abkantungen
radome outer face|Außenfläche des Radoms
quartz inner skin|Innenschale aus Quarzfaser
radome apex|Radomspitze
inner nose cap|Innere Bugkappe
external bonding strips|Äußere Potentialausgleichsstreifen
double sandwich and sealed laminate edge|Doppelte Sandwichstruktur und versiegelte Laminatkante
inner annular shoe and bonding bus|Innerer Ringbeschlag und Masseschiene
# retained fittings and backing pads|# gesicherte Beschläge und Gegenplatten
bonded tapes, braid links and ferrules|Aufgeklebte Bänder, Massegeflechte und Hülsen
weather pedestal and drive housings|Sockel und Antriebsgehäuse des Wetterradars
fork, indexed plugs and ribbed looms|Gabel, kodierte Stecker und gerippte Kabelbäume
weather turntable and trunnions|Drehteller und Lagerzapfen des Wetterradars
weather tilt clevis and backplate|Neigegabel und Rückplatte des Wetterradars
E# Fan cowl|E# Fanverkleidung
LH / Inner frame.#|Links / Innenrahmen.#
LH / Swing link #|Links / Schwenklenker #
LH / Hold-open stay #|Links / Offenhaltestrebe #
RH / Inner frame.#|Rechts / Innenrahmen.#
RH / Swing link #|Rechts / Schwenklenker #
RH / Hold-open stay #|Rechts / Offenhaltestrebe #
E# Fan exhaust|E# Nebenstromauslass
E# Reverser|E# Schubumkehr
Flight|Flug
Wing wheel pocket crown|Decke der Radmulde im Flügel
Wing wheel cove web|Steg der Radmulde im Flügel
Slat # curved tracks|Gebogene Führungen des Vorflügels #
Droop # extended|Kippnase # abgesenkt
Slat # pylon cuff|Pylonmanschette am Vorflügel #
Fixed lip behind Slat #|Feste Lippe hinter Vorflügel #
Slat # extended|Vorflügel # ausgefahren
Inner flap extended|Innere Landeklappe ausgefahren
Mid flap extended|Mittlere Landeklappe ausgefahren
Outer flap extended|Äußere Landeklappe ausgefahren
Flap movement marking|Markierung des Klappenwegs
Raised spoiler #|Störklappe # aufgestellt
Lift rod #|Hubstange #
After|Hinten
Fairing stays and pivots|Streben und Drehpunkte der Verkleidung
Inboard flap support|Innere Landeklappenstütze
`)

register(`
Fin & split rudder|Seitenflosse und geteiltes Seitenruder
Wing box & fairings|Flügelkasten und Verkleidungen
Flight controls|Flugsteuerung
Finish & stencils|Lackierung und Beschriftung
Fitted|Eingebaut
Nozzle, bypass and beam|Düse, Nebenstrom und Träger
Track covers|Schienenabdeckungen
Horizontal stabiliser|Höhenflosse
outboard|Außen
E# Nacelle|E# Triebwerksgondel
Fan and inlet|Fan und Einlauf
Outer shell|Außenschale
Flush fasteners|Bündige Befestigungen
Body frames|Rumpfspanten
Aircraft anatomy|Aufbau des Flugzeugs
Cabin edges|Kabinenabschlüsse
Air distribution|Luftverteilung
Harnesses|Kabelbäume
Ceilings|Decken
Bin lids|Gepäckfachklappen
Section returns|Schnittabschlüsse
Window wells & exit trim|Fensterlaibungen und Türverkleidungen
Vestibules|Vorräume
Washrooms|Waschräume
Rear stair and turn|Hintere Treppe und Treppenbogen
Central structure & pitch trim|Mittelstruktur und Höhenrudertrimmung
Tail frames & APU bay|Heckspanten und APU-Raum
THS skeleton|Gerippe der verstellbaren Höhenflosse
Structural box|Tragkasten
Trim tank & surge bay|Trimmtank und Überlaufkammer
Power unit & accessories|Hilfstriebwerk und Nebenaggregate
Intake, bleed & ejector|Einlauf, Zapfluft und Ejektor
Elevator structure|Höhenruderstruktur
inboard|Innen
Catering|Bordverpflegung
Bay|Einbauraum
Floor structure|Bodenstruktur
Exits & access|Ausgänge und Zugänge
Stair|Treppe
Flight deck frames|Cockpitspanten
passage and crown|Durchgang und Rumpfscheitel
Upper berth|Obere Koje
Nose section edges|Schnittkanten am Bug
Forward stair and upper landing|Vordere Treppe und oberer Absatz
overhead equipment bay|Geräteraum über der Kabine
Crew access and flight deck steps|Crew-Zugang und Stufen zum Cockpit
T Aft hold|T Hinterer Frachtraum
forward throat|Vordere Engstelle
T Freight|T Fracht
T Load systems & floor|T Ladesysteme und Boden
T Wall liners|T Wandverkleidungen
AFT Aft hold|AFT Hinterer Frachtraum
loading bay|Ladebereich
AFT Load systems & floor|AFT Ladesysteme und Boden
AFT Wall liners|AFT Wandverkleidungen
AFT Freight|AFT Fracht
Canoe|Gondelverkleidung
LD Underfloor structure|LD Unterflurstruktur
BULK Bulk compartment|BULK Gepäckraum
BULK Load systems & floor|BULK Ladesysteme und Boden
BULK Wall liners|BULK Wandverkleidungen
BULK Freight|BULK Fracht
EQ # Radome|EQ # Radom
internal returns & front wall|Innere Abschlüsse und Vorderwand
EQ # Floor beams and stepped return|EQ # Bodenquerträger und abgestufter Abschluss
lower shell structure|Untere Schalenstruktur
FD # Instrument panel / CDS|FD # Instrumentenbrett / CDS
FD # Glare shield / automatic flight|FD # Blendschutz / automatische Flugsteuerung
FD # Pedestal / FMS and communications|FD # Mittelkonsole / FMS und Kommunikation
FD # Overhead / electrical, hydraulic and environmental|FD # Dachkonsole / Elektrik, Hydraulik und Klimatisierung
FD # Captain and first officer / seat assemblies|FD # Sitze von Kapitän und Erstem Offizier
FD # Sidesticks, tillers and rudder pedals|FD # Sidesticks, Lenkhandräder und Seitenruderpedale
FD # Flight deck trim / acoustic liner|FD # Cockpitverkleidung / Schalldämmung
FD # Aft stations / door and storage|FD # Hintere Plätze / Tür und Stauraum
electronics banks|Elektronikgestelle
services & dunnage|Versorgungsleitungen und Stützmaterial
FWD Forward hold|FWD Vorderer Frachtraum
FWD Load systems & floor|FWD Ladesysteme und Boden
FWD Freight|FWD Fracht
CCRC Crew rest|CCRC Crew-Ruhebereich
# berths|# Kojen
CCRC Berth shells & personal service units|CCRC Kojenschalen und Bedieneinheiten
CCRC Bedding & curtains|CCRC Bettzeug und Vorhänge
FWD Wall liners|FWD Wandverkleidungen
Edge structure|Randstruktur
Dry centre wing box|Trockener Mittelflügelkasten
Removable covers|Abnehmbare Abdeckungen
FR# centre spar|FR# Mittelholm
Truss ribs|Fachwerkrippen
# carbon rods|# Kohlefaserstäbe
Truss feet & shear ties|Fachwerkfüße und Schubverbinder
Rear access|Hinterer Zugang
Removable doors|Abnehmbare Klappen
FR# rear spar|FR# Hinterholm
Integral tank fittings|Beschläge der Integraltanks
Floor cradles & end frames|Bodenträger und Endspanten
Supplemental cooling & services|Zusatzkühlung und Versorgung
Refrigeration & coolant distribution|Kälteanlage und Kühlmittelverteilung
body gear bay|Rumpffahrwerksschacht
wing gear bay|Flügelfahrwerksschacht
Flight control mechanisms|Mechanik der Flugsteuerung
body truck|Rumpffahrwerksschwinge
EQ # Weather array|EQ # Wetterradarantenne
static display|Standmodell
steerable nose gear|Lenkbares Bugfahrwerk
wheel|Rad
EQ # Wheel well|EQ # Fahrwerksschacht
liner and bridge|Verkleidung und Brücke
Transmission and supports|Kraftübertragung und Halterungen
Intermediate compressor|Mitteldruckverdichter
High compressor|Hochdruckverdichter
High turbine|Hochdruckturbine
Intermediate turbine|Mitteldruckturbine
Low turbine|Niederdruckturbine
Annular combustor|Ringbrennkammer
Core dress|Anbauteile des Kerntriebwerks
High-lift mechanisms|Hochauftriebsmechanik
wing truck|Flügelfahrwerksschwinge
E# # Fan case|E# # Fangehäuse
accessories|Nebenaggregate
cut edges|Schnittkanten
Aisle|Gang
Crown|Rumpfscheitel
Rest equipment|Ausstattung des Ruhebereichs
Bathroom|Waschraum
Rooms|Räume
Bunks|Kojen
Section|Schnitt
core|Kerntriebwerk
fan case|Fangehäuse
Fan bridge|Fansteg
Fixed bridge|Fester Steg
Aft bridge|Hinterer Steg
Aft LH|Hinten links
Aft RH|Hinten rechts
Fan LH|Fan links
Fan RH|Fan rechts
Lip LH|Einlauflippe links
Lip RH|Einlauflippe rechts
`)

register(`
At rest|In Ruhestellung
Main deck entry|Einstieg ins Hauptdeck
Cargo canopy|Geöffnete Frachttür
Bulk hold|Gepäckraum
Captain input|Steuereingabe des Kapitäns
Tail surfaces|Leitwerksflächen
Flap track|Landeklappenführung
Ground spoilers|Bodenstörklappen
Fan cowls|Fanverkleidungen
Accessory case|Nebenaggregategehäuse
Reverser cowls|Verkleidungen der Schubumkehr
Exhaust cowls|Düsenverkleidungen
Close panels|Verkleidungen schließen
On stand|Auf der Parkposition
Overhead lockers|Gepäckfächer
Economy table|Economy-Klapptisch
Window blinds|Fensterblenden
Premium table|Premium-Economy-Klapptisch
Economy service|Service in der Economy Class
Premium service|Service in der Premium Economy
First service|Service in der First Class
First sleep position|Liegeposition der First Class
Business sleep position|Liegeposition der Business Class
Gear travel|Fahrwerksbewegung
Wing load|Flügelbelastung
Fan turns|Fanumdrehungen
E# # LP fan|E# # Niederdruckfan
E# # Spinner|E# # Spinner
E# # Outlet guide vanes and twelve structural struts|E# # Austrittsleitschaufeln und zwölf Tragstreben
E# # Bypass duct|E# # Nebenstromkanal
E# # Core fairing and primary nozzle|E# # Kerntriebwerksverkleidung und Primärdüse
E# # Exhaust plug|E# # Düsenkonus
E# # Rear bearing supports|E# # Hintere Lagerstützen
E# # Three concentric spools|E# # Drei konzentrische Wellen
annular combustor|Ringbrennkammer
E# # IP compressor|E# # Mitteldruckverdichter
eight stages|Acht Stufen
E# # HP compressor|E# # Hochdruckverdichter
six stages|Sechs Stufen
E# # HP turbine|E# # Hochdruckturbine
E# # IP turbine|E# # Mitteldruckturbine
E# # LP turbine|E# # Niederdruckturbine
five stages|Fünf Stufen
E# # Fan containment|E# # Fanberstschutz
core casings, flanges and manifolds|Kerntriebwerksgehäuse, Flansche und Verteiler
E# Wing junction fairing and thermal shield|E# Verkleidung des Flügelanschlusses und Hitzeschild
E# Fasteners, hinges and joints|E# Befestigungen, Scharniere und Fugen
Lamp shelf|Leuchtenträger
Keel|Kiel
Wall thickness|Wandstärke
port section|Schnitt links
sill|Schwelle
door|Tür
U wall|Wand im Oberdeck
vestibule|Vorraum
U stairs|Treppe im Oberdeck
Plan rail|Grundrissleiste
M wall|Wand im Hauptdeck
Sill|Schwelle
M stairs|Treppe im Hauptdeck
Rest|Ruheposition
Open|Offen
Articulated supports and threshold|Gelenkstützen und Schwelle
First and Premium|First Class und Premium Economy
Exposed laminates|Freiliegende Laminate
Business and Economy|Business Class und Economy Class
Rear cabins|Hintere Kabinen
`)

register(`
Cantilever and folded damask|Kragarm und gefaltete Damastserviette
Caviar, onion and gauze-wrapped lime|Kaviar, Zwiebeln und Limette im Mulltuch
Champagne, napkin, cruet and flatware|Champagner, Serviette, Menage und Besteck
Egg, olive oil, butter and bread|Ei, Olivenöl, Butter und Brot
Welcome drink and almonds|Begrüßungsgetränk und Mandeln
Orange juice and crackers|Orangensaft und Cracker
Beef stew, potato and garden vegetables|Rindergulasch mit Kartoffeln und Gartengemüse
China cup, coffee and napkin|Porzellantasse, Kaffee und Serviette
Sesame roll, greens and strawberry brownie|Sesambrötchen, Blattsalat und Erdbeerbrownie
Melamine, folded paper and flatware|Melamingeschirr, Papierserviette und Besteck
Polenta and broccoli in crimped foil|Polenta und Brokkoli in einer Aluschale
Roll, salad and fresh fruit|Brötchen, Salat und frisches Obst
Still water|Stilles Wasser
Apple spritzer and crackers|Apfelschorle und Cracker
Arm cap|Armlehnenkappe
Arm sleeve|Armlehnenhülle
Backrest|Rückenlehne
Bin stay|Gepäckfachstütze
Bearing|Lager
Guide|Führung
Ram|Stellzylinder
Calf rest|Wadenstütze
Carry-ons|Handgepäck
Double divider|Doppelte Trennwand
LH / Inner frame|Links / Innenrahmen
RH / Inner frame|Rechts / Innenrahmen
Inner leaf|Inneres Klappenblatt
Keypad|Tastenfeld
Lap belt|Beckengurt
Arm|Arm
Shades #|Fensterblenden #
Outer leaf|Äußeres Klappenblatt
Pillow|Kissen
Privacy blind|Sichtschutz
Recliner slide #|Sitzführung #
Seat pan|Sitzschale
Seatback tray|Klapptisch an der Rückenlehne
Table pedestal|Tischfuß
Table well cover|Abdeckung des Tischfachs
Tray latch|Tischverriegelung
Flower spotlights and satin brackets|Blumenstrahler und satinierte Halterungen
Lens|Linse
Rose|Rose
Wall lamp|Wandleuchte
`)

register(`
swinging hook|Schwenkhaken
twin sensors, pawl and leads|Zwei Sensoren, Sperrklinke und Leitungen
Forward LH|Vorn links
leaf|Klappenblatt
edge returns and goosenecks|Randabkantungen und Schwanenhalsscharniere
hinge guides|Scharnierführungen
sliding carriers|Gleitschlitten
jack lug|Zylinderlasche
jack bracket|Zylinderhalterung
Forward LH jack|Stellzylinder vorn links
Aft LH jack|Stellzylinder hinten links
Forward RH|Vorn rechts
Forward RH jack|Stellzylinder vorn rechts
Aft RH jack|Stellzylinder hinten rechts
Door #|Klappe #
Sleeve #|Hülse #
Shield #|Schutzblech #
Ribbed walls and service lines|Verrippte Wände und Versorgungsleitungen
Splayed threshold|Aufgeweitete Schwelle
Trunnion well|Lagerzapfenschacht
Fluted cover, sills and feed tubes|Gerippte Abdeckung, Schwellen und Zuleitungen
Channel|Kanal
Rolled side returns|Gewalzte Seitenabschlüsse
Inner reinforcement and seals|Innere Verstärkung und Dichtungen
Three hinge knuckles and jack shoes|Drei Scharniergelenke und Zylinderschuhe
Main door actuator heels|Auflager der Hauptklappenzylinder
Auxiliary door|Hilfsklappe
Radiused chine|Abgerundete Kante
Leg fairing|Federbeinverkleidung
Hinged door|Schwenkklappe
Fairing hinge barrels|Scharnierhülsen der Verkleidung
Fixed hinge brackets|Feste Scharnierböcke
Fairing links, sills and hinge barrels|Verkleidungslenker, Schwellen und Scharnierhülsen
Inner main door|Innere Hauptklappe
Outer main door|Äußere Hauptklappe
Centre shutter|Mittlere Verschlussklappe
hinge straps|Scharnierbänder
Shutter return|Klappenabschluss
Carrier shoulder I#|Trägerschulter I#
Carrier fold I#|Trägergelenk I#
Actuator I#|Stellantrieb I#
Carrier shoulder O#|Trägerschulter O#
Carrier fold O#|Trägergelenk O#
Actuator O#|Stellantrieb O#
Sill castings and carrier journals|Schwellengussteile und Trägerzapfen
pressure beads|Drucksicken
Return trays, pipe combs and lamps|Auffangwannen, Rohrhalter und Leuchten
Travel|Verfahrweg
Night layout|Nachtkonfiguration
Compact upper closets|Kompakte Schränke im Oberdeck
Vestibule drapes|Vorhänge im Eingangsbereich
`)

register(`
E# Fan module|E# Fanmodul
E# Nozzle and bypass|E# Düse und Nebenstrom
E# Core|E# Kerntriebwerk
three shafts|Drei Wellen
E# Pylon|E# Triebwerkspylon
Landing and taxi lights|Lande- und Rollscheinwerfer
wing roots|Flügelwurzeln
CCRC Roof|CCRC Decke
remove for cutaway|Für den Schnitt ausblenden
FWD Roof|FWD Decke
T Roof|T Decke
AFT Roof|AFT Decke
BULK Roof|BULK Decke
Tailcone access markings|Zugangsmarkierungen am Heckkonus
# Upper|# Oben
# Lower|# Unten
# FR# front spar|# FR# Vorderholm
Rib # & wing joint|Rippe # und Flügelanschluss
Wing roots|Flügelwurzeln
Air generation units|Klimatisierungsaggregate
Skeleton|Gerippe
Rudder structure|Seitenruderstruktur
Lower berth|Untere Koje
Slot diffusers|Schlitzluftauslässe
Section edges|Schnittkanten
Open doors|Geöffnete Türen
Hinges and trunnions|Scharniere und Lagerzapfen
Nose devices|Vorderkantenklappen
High-lift flaps|Hochauftriebsklappen
Spoiler rods|Störklappengestänge
Fairings|Verkleidungen
Dropped hinge links|Tiefergelegte Scharnierlenker
Cabin mechanisms|Kabinenmechanik
Recliners|Verstellbare Sitze
Premium fittings|Ausstattung der Premium Economy
Economy fittings|Ausstattung der Economy Class
E# Nacelle access|E# Gondelzugang
High-lift gear|Hochauftriebssystem
Moving|Beweglich
Door mechanisms|Türmechanismen
Links • C#|Gelenkstangen • C#
Links • M#L|Gelenkstangen • M#L
Links • M#R|Gelenkstangen • M#R
Links • U#L|Gelenkstangen • U#L
Links • U#R|Gelenkstangen • U#R
Nose wheels and lower leg|Bugräder und unteres Federbein
Retraction and supports|Einziehmechanismus und Stützen
Doors and retracting links|Klappen und Einziehgestänge
Wheel well sills|Fahrwerksschachtschwellen
Wing gear stowed|Flügelfahrwerk eingefahren
Bogie and wheel sets|Fahrwerksschwinge und Radsätze
Wheel # L|Rad # links
Wheel # R|Rad # rechts
Body gear stowed|Rumpffahrwerk eingefahren
Recessed lenses|Versenkte Linsen
Wing gears|Flügelfahrwerke
Body gears|Rumpffahrwerke
Wheel wells|Fahrwerksschächte
after lights out|Nach dem Ausschalten der Beleuchtung
Returned skins and fixed fittings|Abgekantete Außenhaut und feste Beschläge
Recut shells and access lines|Angepasste Schalen und Wartungsfugen
Air inlet|Lufteinlass
Nose # Fixed shoulder and sockets|Bug # Fester Ansatz und Aufnahmen
Nose # Lift-away radome|Bug # Abnehmbares Radom
Nose # Antenna drive and plugs|Bug # Antennenantrieb und Stecker
Nose # Weather antenna|Bug # Wetterradarantenne
# Flight deck, rudders and elevators|# Cockpit, Seiten- und Höhenruder
# High lift and spoilers|# Hochauftrieb und Störklappen
# Airfoils, controls and skin|# Tragflächenprofile, Steuerflächen und Außenhaut
# Wing boxes, tanks and circuits|# Flügelkästen, Tanks und Leitungssysteme
`)

const numeric = /\d+(?:\.\d+)?/g
function lookup(text) {
  const exact = labels.get(text)
  if (exact) return exact
  const digits = text.match(numeric)
  if (!digits) return undefined
  let i = 0
  return labels.get(text.replace(numeric, '#'))?.replace(/#/g, () => digits[i++])
}

function phrase(text) {
  const value = lookup(text)
  if (value) return value
  if (/^\d+\.\d+ m$/.test(text)) return text.replace('.', ',')
  const group = /^(\d+ )(.+)$/.exec(text)
  if (group && lookup(group[2])) return group[1] + lookup(group[2])
  const seat = /^(Seat|Bed) (\d{1,2}[A-K])$/.exec(text)
  if (seat) return labels.get(seat[1]) + ' ' + seat[2]
  const side = /^(Port|Starboard) (.+)$/.exec(text)
  if (side && lookup(side[2])) return lookup(side[2]) + (side[1] === 'Port' ? ' links' : ' rechts')

  // Keep the model's assembly numbers, wheel designators and duplicate suffixes.
  const copy = /^(.+)(\.\d{3})$/.exec(text)
  if (copy && lookup(copy[1])) return lookup(copy[1]) + copy[2]
  const gear = /^((?:NLG|[WB]LG–[LR])(?: \d+(?: [LR])?)?|\d+ [LR]) (.+)$/.exec(text)
  if (gear && lookup(gear[2])) return gear[1] + ' ' + lookup(gear[2])
  const rotor = /^(Running )?(P\d+ E\d+(?: [LR])?) (.+)$/.exec(text)
  if (rotor) {
    const [, running, code, part] = rotor
    return code + (running ? ' in Betrieb' : '') + ' ' + (lookup(part) || part)
  }
  const cover = /^(.+) \/ (E\d+.*)$/.exec(text)
  if (cover && lookup(cover[1])) return lookup(cover[1]) + ' / ' + phrase(cover[2])
  return text
}

export function germanLabel(text) {
  if (!text || typeof text !== 'string') return text
  const key = text.trim().replace(/\s+/g, ' ')
  const translated = lookup(key) || key.split(/( [•·] )/).map((part,i) => i%2 ? part : phrase(part)).join('')
  return translated === key ? text : translated
}
