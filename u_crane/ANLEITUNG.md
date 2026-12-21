# U-Crane Drive 0.10.0

## Installation und erste Fahrt

1. Blender 5.3 auf dem Apple-Silicon-Mac öffnen. Unter **Edit → Preferences → Get Extensions** rechts oben das Menü öffnen, **Install from Disk…** wählen und die ZIP ungeöffnet auswählen. Unter **Add-ons** prüfen, dass **U-Crane Drive** aktiviert ist.
2. Im 3D-Viewport **N → U-Crane** öffnen. In der mitgelieferten Beispielkopie sind Auto, Tracking-Punkt und Kamera bereits gewählt. In der ursprünglichen Rennstrecke heißt das bewegte Fahrzeug-Rig **Cube**, der Zielpunkt **RIG_cam_target** und die Kamera **CAM_chase**.
3. Das Setup braucht ein Objekt, dessen Weltposition sich bewegt. Ein eigener Tracking-Punkt kann ein am Auto geparentetes Empty sein. Für einen Punkt im Innenraum genügt auch **Ziel lokal** als XYZ-Versatz im Koordinatensystem des Zielobjekts. Ohne Zielobjekt gilt der lokale Raum des Autos. Die Kameravorlage übernimmt die statischen optischen Einstellungen. Ohne Vorlage verwendet das Add-on die Szenenkamera oder eine neue 35-mm-Kamera.
4. Start und Ende festlegen, Profil wählen und **Profil als neuen Take erzeugen** drücken. Chase folgt hinter dem Wagen, Push schaut von vorn zurück. Side fährt rechts parallel. Counter Move wandert von schräg vorn über die rechte Fahrzeugseite nach schräg hinten. Höhe gilt ab dem Ursprung des Fahrzeug-Rigs. Der seitliche Versatz folgt der horizontalen Fahrtrichtung.
5. DualSense per USB-Datenkabel oder Bluetooth mit macOS verbinden. **Verbindung & Eingaben prüfen** zeigt beide Sticks, beide Trigger und die Namen gedrückter Tasten. Sticks loslassen, Neutralwerte prüfen und die Dead Zone bei Bedarf knapp oberhalb der Abweichung einstellen. **Esc** schließt die Diagnose.
6. **Kamera öffnen & mit DualSense fahren** öffnet die Kamera am Startframe. In Ruhe den Ausschnitt einstellen. **X** startet die Zeit und die Aufnahme. Ein zweites **X**, das Abschnittsende, **Esc** oder ein Verbindungsabbruch sichert die bis dahin aufgenommenen Frames als neuen Take. Esc vor der Aufnahme stellt die vorherige Ansicht wieder her.
7. Unter **Review** einen Take markieren. **Im Bild vergleichen** schaltet am aktuellen Frame auf diese Kamera. **Abspielen** setzt die Vorschaugrenzen des Takes und startet die Wiedergabe. Mit der Leertaste stoppen. **Geglättete Kopie anlegen** erhält den Ausgangstake. **Ausgangsprofil ins Setup laden** übernimmt die Generatorparameter. **Rig-Keyframes auswählen** markiert die Objekte für Dope Sheet und Graph Editor.
8. Takes bleiben zunächst in der offenen Szene. **File → Save As…** speichert sie zusammen mit der Szene in einer neuen .blend-Datei. Der ausgewählte Take wird zur Szenenkamera. Bei Projekten mit Kameraschnitten können vorhandene Timeline-Kameramarker die Szenenkamera beim Abspielen wechseln.

**Kamerabild prüfen.** Unter Drive öffnet **Aktive Kamera öffnen** das Bild im aktuellen 3D-Viewport. In Laguna Seca folgt **RIG_cam_target** dem Porsche. Eine Rennlinienkurve als Tracking-Punkt richtet die Kamera auf den Ursprung der Kurve.

## Belegung

| Eingabe | Funktion |
| --- | --- |
| Rechter Stick horizontal / vertikal | Gimbal schwenken / neigen |
| Linker Stick horizontal / vertikal | Arm um die Basis schwenken / heben und senken. Unter Einstellungen lassen sich Armlänge, Armtempo und Dämpfung ändern. |
| L1 / R1 | Kamera nach links / rechts rollen |
| L2 / R2 | Kamerawagen bremsen / beschleunigen |
| Steuerkreuz oben / unten | Chase / Push. Übergang auf einem Bogen um das Auto, bei 180° rund 1,2 s. |
| Steuerkreuz links / rechts | Je Druck 50 cm nach links / rechts. Im Drive funktionieren auch die vier Tastaturpfeile. |
| X | Aufnahme starten / speichern |
| Quadrat | Shake umschalten |
| Dreieck | Pan, Tilt und Roll zentrieren. Die Crane-Position bleibt erhalten. |
| Esc | Diagnose oder Drive beenden. Laufende Teilaufnahme sichern. |

## Keyframes und Shake

Jeder Take erhält eine eigene Collection mit Crane, Gimbal und Kamera. Positionskeys liegen an Kranfuß und Armspitze, Rotationskeys am Gimbal. Die Kamera speichert Shake-Schaltpunkte in der Eigenschaft **Shake**. Unter den Custom Properties der Take-Kamera lassen sich **Hz** und **Degrees** auch nach der Aufnahme verändern. Ein deterministischer Sinus-Driver pro Achse wertet diese über die Framezahl aus. Die Wiedergabe und das Rendering gebackener Takes funktionieren ohne angeschlossenen Controller.

Die Aufnahmedauer folgt einer monotonen Uhr und der Szenenbildrate. Verpasst der Viewport einen Anzeigeframe, berechnet der Recorder die Zwischenframes mit dem zuletzt bekannten Controllerzustand. Sehr kurze Tastendrücke vollständig zwischen zwei Abfragen können bei stockendem Blender unentdeckt bleiben. Während Drive hat Blender den Eingabefokus. Beim Wechsel in ein anderes Fenster endet die Fahrt und der aktuelle Teil wird gesichert.


## Kamerawagen und Arm

Der Wagen folgt zunächst dem Tempo des Motivautos. Ab der ersten Pedaleingabe gilt die eigene Geschwindigkeit entlang der Fahrroute. R2 gibt Gas, L2 bremst bis zum Stillstand. Beim Loslassen rollt der Wagen mit der erreichten Geschwindigkeit weiter. Bremst das Motivauto, kann der Kamerawagen auch mit neutralen Triggern aufschließen. Das Tempo erscheint in km/h im Drive-Panel.

Für eine Vorbeifahrt die seitliche Spur **vorher** mit Steuerkreuz links/rechts einstellen. Die Trigger verändern ausschließlich die Längsbewegung. Der Kamerawagen folgt der abgetasteten Fahrroute, am Ende des gewählten Abschnitts wird deren Endrichtung fortgesetzt.

Der Fuß sitzt fest auf dem Kamerawagen. Der linke Stick schwenkt und hebt den Arm bei konstanter Länge. Bei Asphaltkontakt begrenzt das Rig den Senkwinkel. Als Fahrbahn das statische Straßenmesh wählen. **Kreis** wechselt durch 10, 15, 20, 25, 35, 50, 85, 100 und 135 mm auf Vollformat. Objekt, Ziel und Straße lassen sich aus der aktiven Auswahl übernehmen.

## Pedale und Live-Vorschau

R2 und L2 werden analog abgetastet. Drive zeigt den gemessenen Triggerweg in Prozent, den resultierenden Beschleunigungsbefehl in m/s² und das aktuelle Tempo. Die Pedale haben eine eigene Totzone von 1 %. **Feindosierung** mischt eine lineare und eine kubische Kennlinie. Bei 0 % ist die Kennlinie linear. **Vollgas** und **Vollbremsung** lassen sich getrennt einstellen. Loslassen beendet den Beschleunigungsbefehl sofort.

Während der Aufnahme zählt **Vorschau übersprungen** jene Zeitschritte, für die der Recorder Zwischenframes berechnet, aber nur das jüngste Bild an Blender übergibt. Eine steigende Zahl weist auf eine stockende Live-Vorschau hin. Die Keyframes werden auch für diese Zwischenframes erzeugt. Der Zähler misst weder die Monitorfrequenz noch Ruckler innerhalb eines einzelnen Bildes.

## Kran auf Steigungen und Take-Verwaltung

Der Kranfuß übernimmt die lokale Längs- und Querneigung der gewählten Fahrbahn. Der linke Stick schwenkt und hebt relativ zu dieser Montagefläche. Am unteren Anschlag endet der angeforderte Hub am tatsächlich erreichbaren Winkel. Der nächste Hub nach oben setzt direkt dort an.

Im Review den Take anklicken und auf **−** rechts neben der Liste drücken. Das entfernt die Take-Kamera und die zugehörigen Rig-Objekte. Blender-Undo stellt den Take wieder her. Beim Löschen der aktiven Kamera übernimmt ein benachbarter Take oder eine andere vorhandene Kamera.

## Überflug, Bird und MP4

Beim Überfliegen führt der Gimbal die Bildachsen durch die Senkrechte weiter. Der Tracking-Punkt bleibt anvisiert. Der Horizont kann nach der Passage kopfüber stehen. Mit L1/R1 kannst du den Roll bewusst gestalten.

**Bird** startet am Startframe aus der Kameravorlage, ersatzweise aus der Szenenkamera oder dem Viewport. Der linke Stick fliegt vorwärts, rückwärts und seitwärts. Der rechte Stick dreht und neigt die Kamera. L2 sinkt, R2 steigt. Beide Trigger sind analog. Beim Blick senkrecht nach unten bleibt der Flug horizontal. Flugtempo, Steigtempo und Dämpfung lassen sich getrennt einstellen. L1/R1 rollen, Kreis wechselt die Brennweite, Dreieck nivelliert Tilt und Roll. X startet/stoppt wie bei den Crane-Takes. Bird braucht kein Fahrzeug. Steuerkreuz hoch und runter wechselt die Geschwindigkeitsstufe.

In **Review** den Take auswählen, Zielordner einstellen und **Take als MP4 exportieren** klicken. Für eine Serie mehrere Takes anhaken und **Markierte Takes nacheinander rendern** wählen. Die Reihenfolge entspricht der Liste. Pro Take entsteht eine H.264-MP4 mit seiner Kamera, seinem vollständigen Framebereich und der Szenenbildrate. Der Vorschau-Render verwendet Szenenmaterialien und Bildtexturen, maximal 960 Pixel an der langen Seite, zwei Cycles-Samples und Entrauschung. Währenddessen bleibt die Arbeitsdatei bedienbar. Änderungen nach Queue-Start gelten erst für den nächsten Export.

## Arm und Bodenabstand ab 0.8

Der linke Stick steuert die Winkelgeschwindigkeit beider Gelenke. Diagonal bleibt das gemeinsame Tempo begrenzt. Als Ausgangspunkt eignen sich 42 °/s und 0,12 s Arm-Dämpfung. Bei älteren Szenen können eigene Werte gespeichert sein. Dreieck zentriert den Kopf auch bei laufendem Schwenk.

Das Rig mittelt die Montagefläche über je drei Meter vor und hinter dem Fuß. Bei gewähltem Straßenmesh folgt der Kamerakopf tiefen Bodenwellen mit einer Reserve von 1,8 cm über der geglätteten Fläche. Die Mindesthöhe gilt an der Spitze gegenüber dem tatsächlichen Mesh. Der Schutz berücksichtigt die Straße, andere Hindernisse im Bild lassen sich frei durchfahren. Bestehende Takes behalten ihre Keyframes. Für das neue Fahrverhalten eine neue Fahrt starten.

## Hardmount

1. Im Profil **Hardmount** wählen. Als Fahrzeug die animierte Karosserie oder ihr gemeinsames übergeordnetes Rig angeben. Die Fahrzeugfront ist beim Norwegen-SUV **+X**. Bei anderen Modellen die lokale Längsachse wählen. Lokales +Z zeigt nach oben.
2. Unter Montage eine Perspektive wählen. Die Stoßfänger schauen auf die Straße, Front und Heck zurück aufs Auto. Dazu kommen Dach vorwärts/rückwärts, Flanke links/rechts und Vorderrad links/rechts. Als Einstieg eignen sich 25 oder 35 mm.
3. Der Abstand beginnt am umschließenden Quader aller renderbaren Fahrzeug-Meshes inklusive untergeordneter Teile am Startframe. Ein Presetwechsel setzt den empfohlenen Abstand. Feinversatz in Metern verschiebt den Montagepunkt zusätzlich nach vorn, rechts oder oben. Negative Werte kehren die Richtung um.
4. **Kamera öffnen & mit DualSense fahren** zeigt die Perspektive. Links hoch vergrößert den Abstand, links runter verringert ihn. Mit **X** rastet die Position für den Take ein. Rechts schwenken und neigen, L1/R1 rollen, Dreieck zur Preset-Blickrichtung, Kreis für Brennweite, Quadrat für Shake. Erneut X oder Esc sichert die Aufnahme. Für eine starre Einstellung ohne Controller **Hardmount als Take anlegen** wählen.
5. Die Kamera folgt Position und Rotation des Fahrzeugs einschließlich Wanken und Nicken. Spätere Änderungen der Fahrzeugfahrt wirken sich auf Hardmount-Takes aus. Gimbal-Keyframes bleiben relativ zum Fahrzeug editierbar. Der Montagepunkt hat keine automatische Hinderniskorrektur. Vor der Aufnahme den Bildausschnitt prüfen.

## Live-Vorschau und Bird-Tempo ab 0.10

**Hardmount** zeigt beim Ändern von Montage, Abstand oder Feinversatz automatisch den Bildausschnitt im aktuellen 3D-Viewport. Mit **Live-Vorschau** lässt sich das Bild auch vorher öffnen. Die Vorschau folgt der aktuellen Timeline-Position. Brennweite und Versatz lassen sich direkt beurteilen. **Live-Vorschau beenden** stellt die vorherige Ansicht wieder her. Beim Start einer Fahrt, Speichern oder Profilwechsel endet die Vorschau. Erst das Anlegen oder Aufnehmen eines Takes speichert die Fahrt.

**Bird** zeigt die horizontale Höchstgeschwindigkeit bei vollem Stickausschlag in km/h. Einen Wert direkt eingeben oder eine der neun Schnelltasten wählen. Während des Flugs schaltet ↑ eine Stufe höher und ↓ eine Stufe tiefer, auch während der Aufnahme. Das Starttempo bleibt für die nächste Fahrt gespeichert. Teilweiser Stickausschlag dosiert das Tempo. Die Flug-Dämpfung wirkt auch beim Umschalten. Der Istwert umfasst die vertikale Bewegung. Steigen und Sinken bleiben separat in m/s einstellbar. 1.800 km/h entsprechen 500 m/s oder bei 25 fps 20 Metern pro Bild.
