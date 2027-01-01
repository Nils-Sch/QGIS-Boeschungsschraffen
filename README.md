# Böschungsschraffen für QGIS

Das Plugin zeichnet zwischen Oberkante (OK) und Unterkante (UK) einer Böschung abwechselnd lange und kurze Schraffen. Jede Schraffe ist ein eigenes Polygon. Breite und Länge lassen sich variieren, etwa für die Rekonstruktion historischer Karten.

**[Boeschungsschraffen.zip herunterladen](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/refs/heads/main/Boeschungsschraffen.zip)** · Version 0.3.0 · experimentell · QGIS ab 3.34 laut Plugin-Metadaten

## Installation

In QGIS unter **Erweiterungen → Erweiterungen verwalten und installieren → Aus ZIP installieren** die verlinkte Datei auswählen. Die ZIP bleibt gepackt. Das automatisch erzeugte GitHub-Quellarchiv hat eine andere Ordnerstruktur.

## Erste Böschung zeichnen

1. Einen Linienlayer in einem Koordinatensystem mit der Einheit Meter anlegen. Ein Textfeld `typ` hinzufügen. Fehlt es, verwendet das Plugin `klasse`.
2. Zwei etwa parallele Linien zeichnen. Der Oberkante den Wert `ok` und der Unterkante `uk` geben. Änderungen speichern und beide Linien auswählen.
3. **Böschungsschraffen** starten, Kantenlayer wählen und die Kantenform auf **Offene Linien** setzen. Die Endpunkte dürfen offen bleiben.
4. Zum Ausprobieren **Neuer temporärer Layer** wählen und mit **OK** bestätigen. Für ein dauerhaftes Ergebnis ein neues GeoPackage anlegen oder den temporären Layer exportieren.

## Geschlossene Formen und mehrere Paare

Geschlossene Linien als zwei Ringe zeichnen. Bei Polygonen zwei separate, ineinanderliegende Flächen ohne Löcher verwenden. Jede Kante muss zusammenhängend und frei von Selbstschnitten sein.

Ohne Auswahl berücksichtigt das Plugin alle OK- und UK-Objekte des Eingabelayers. Die Anzahl muss übereinstimmen. Das Plugin ordnet die Kanten nach räumlicher Ähnlichkeit zu. Bei dicht beieinanderliegenden Böschungen empfiehlt es sich, jeweils nur ein Paar auszuwählen.

## Weiterarbeiten

Ist ein Ausgabelayer im Projekt verknüpft, lässt er sich erneut verwenden. **Nur ergänzen** behält vorhandene Paare bei. Beim Aktualisieren ohne diese Option werden die Schraffen der bearbeiteten Paare ersetzt. Anschließend die Layeränderungen speichern.

Für eine historische Darstellung können die Kanten nach dem Erzeugen ausgeblendet werden. Die Schraffen bleiben als eigenständige Geometrien erhalten.

## Prüfsumme

SHA-256 von `Boeschungsschraffen.zip`

`3fe5e3e5524e643cecd45c5a21f3c7ce4c87ce18e49cf0128b6df91543abfe52`
