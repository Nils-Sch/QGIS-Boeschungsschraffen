# Hachure Designer 0.4.5

**[GitHub-Vorabversion · GitHub pre-release 0.4.5](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/releases/tag/v0.4.5)**

Die Abbildungen zeigen eine frühere Version. Die neue Schaltfläche mit rotem Minus und die Stiloptionen sind dort noch nicht zu sehen.

The screenshots show an earlier version without the red minus button and style controls.

Fehlende Farbe oder Deckkraft sowie 0 % ergeben eine transparente Füllung. Missing colour or opacity and zero opacity produce a transparent fill.

### 0.4.5 · Böschung entfernen / Remove slope

Mit dem zweiten Button (rotes Minus) auf eine sichtbare Schraffe oder in den zugehörigen Flächenstreifen klicken. Die Bestätigung zeigt Layer und Objektzahlen. Bitte vor dem Bestätigen prüfen. Nur die aktuell verknüpften Ausgaben mit derselben Paar-ID werden bearbeitet, auch wenn ein zugehöriger Layer ausgeblendet ist. OK und UK bleiben erhalten. Bei überlappenden Treffern eine eindeutige Stelle wählen. Esc oder Rechtsklick beendet das Werkzeug. Änderungen in jedem betroffenen Layer separat speichern oder rückgängig machen. Eine erneute Erzeugung aus den Kanten kann die Böschung wiederherstellen. Z-Koordinaten der Eingabe bleiben erhalten. Die Berechnung und Ausgabe erfolgen in 2D.

Use the second button (red minus) and click a visible hachure or the corresponding area strip. Check the listed layers and feature counts before confirming. Only currently linked outputs with the same pair ID are edited, including hidden counterparts. Source edges are retained. For overlapping hits, choose an unambiguous location. Esc or right-click exits. Save or undo separately in each affected layer. Regenerating from the edges can recreate the slope. Input Z coordinates are preserved. Calculation and output are 2D.

### Neu in 0.4.3 · New in 0.4.3

**Stil als Standard speichern** merkt sich die Schraffenparameter, Kantenform, Ringschluss, Ausgabeart und Flächengestaltung im aktuellen QGIS-Profil. Der Standard gilt projektübergreifend für neue Durchläufe. Für den ursprünglichen Standard **Werkseinstellungen laden** und erneut speichern. Layer, Auswahl, Überschreiben und Fehlerbehandlung bleiben davon unabhängig.

**Fehlerhafte Böschungen ignorieren und markieren** ist zunächst ausgeschaltet. Aktiviert verarbeitet das Werkzeug bei direkter Kantenauswahl nur gegenseitig eindeutig nächste Nachbarn nach Hausdorff-Distanz mit je einer OK und UK. Bei eng benachbarten Böschungen im Zweifel ein Paar separat auswählen. Bei verknüpften Schraffen gelten die gespeicherten Kantenpaare. Fehlerhafte Paare werden ausgelassen, bestehende Ergebnisse bleiben für diese Paare erhalten. Ab 0.4.4 bleiben die ausgewählten Kanten erhalten. Das Fenster bleibt bei Fehlern offen und hebt die betroffenen Geometrien pink mit weißem Rand hervor. **Nur Fehlerkanten auswählen** reduziert die Auswahl im Kantenlayer auf die auffälligen Kanten. Die Markierung zeigt das letzte Prüfergebnis. Nach der Korrektur erneut anwenden oder das Fenster schließen, um sie zu entfernen. Zwei vertauschte Rollen lassen sich ohne Höheninformation nicht zuverlässig erkennen.

**Save style as default** stores hachure parameters, edge type, closure tolerance, output type and area styling across projects in the current QGIS profile. To restore the original default, **Load factory defaults** and save again. Layers, selection, overwrite and error handling are independent of this preference.

**Skip and select faulty slopes** is off by default. When enabled for direct edge input, only unique mutual nearest neighbours by Hausdorff distance with one crest and one toe are processed. Select a single pair if nearby slopes are ambiguous. Linked hachures use stored pairs. Failed pairs retain existing results. Since 0.4.4 the original selection is preserved. On errors the dialog stays open and highlights faulty edges in pink with a white outline. **Select only faulty edges** restricts the edge layer selection to those features. Highlights show the last check. Apply again after correcting the edges or close the dialog to clear the highlights. Swapped roles cannot be reliably identified without height information.

**Böschungsschraffen und farbige Böschungsflächen für QGIS** · Editable slope hachures and fills for QGIS


| Historische Karte · Historical map | Vektordaten · Vector layers |
|---|---|
| ![Böschungen auf historischer Karte · Slopes on a historical map](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_1.png) | ![Schraffen und Flächen · Hachures and fills without the basemap](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_2.png) |

[Deutsch](#deutsch) · [English](#english) · [GitHub](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen) · [Issues](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/issues)

## Deutsch

### Entwicklung und KI-Unterstützung

Nils Schneekloth hat Hachure Designer im unabhängigen privaten Projekt **WebGIS Eiderkanal** gemeinsam mit **ChatGPT (OpenAI)** entwickelt. Nils erarbeitete das fachliche Konzept und die kartografischen Anforderungen, testete das Werkzeug in der Praxis und bewertete die Ergebnisse. ChatGPT erzeugte den Programmcode und unterstützte die Dokumentation.

**Experimentelle Version 0.4.5** · WebGIS Eiderkanal

**Neu in 0.4.2** Die zweisprachige Anleitung und die Angaben zur Entwicklung wurden ergänzt. Der Programmcode ist gegenüber 0.4.1 unverändert.

**Seit 0.4.1** Die Variation wird für jede Schraffe und Eigenschaft einzeln berechnet. Vorhandene Geometrien bleiben erhalten. Bei einer Neuberechnung mit Variation kann sich das Muster gegenüber 0.4.0 ändern.

### Voraussetzungen und Tests

| QGIS Desktop unter Windows 11 | Python | Qt | Automatisierter Test |
|---|---|---|---|
| 3.44.15 Solothurn | 3.12.15 | 5.15.13 | bestanden |
| 4.2.3 Belém do Pará | 3.12.15 | 6.11.0 | bestanden |

Der Bereich 3.34–4.99 in den Metadaten gibt die vorgesehenen Versionen an. Getestet wurden die beiden oben genannten Installationen. Für Linux und macOS liegen keine Testergebnisse vor.

**Abhängigkeiten.** QGIS Desktop mit Python-Unterstützung, PyQGIS, Qt über `qgis.PyQt` und die Python-Standardbibliothek genügen. Für GeoPackage nutzt das Werkzeug den mitgelieferten GDAL/OGR-Treiber und `sqlite3`. Keine weiteren Plugins, pip-Pakete, Konten oder Webdienste erforderlich.

**Testumfang.** Der automatisierte Test verwendet den echten Dialog mit einer simulierten QGIS-Hauptoberfläche. Er setzt die Auswahl per API und prüft zwei aufeinanderfolgende Paare, Anwenden und OK, temporäre Ausgaben, erneutes Öffnen, Entfernen des Quelllayers und Entladen. Die Beispielgeometrien ergeben bei kombinierter Ausgabe mit den Standardwerten 74 Schraffen und zwei Flächen. Der Test schreibt beide Tabellen in ein GeoPackage, prüft die Objektzahlen und die Gültigkeit der beiden Flächen und erkennt einen bereits belegten Tabellennamen. Mausbedienung und Installation im Erweiterungsmanager sind separate Praxistests.

### Schnellstart

Für die manuelle Installation die gepackte Datei **Hachure-Designer-0.4.5.zip** verwenden. Das automatisch erzeugte GitHub-Quellarchiv hat eine andere Verzeichnisstruktur.

Hachure Designer erzeugt lange und kurze Böschungsschraffen als einzeln bearbeitbare Polygone. Die Oberfläche folgt der QGIS-Sprache. Für andere Sprachen als Deutsch erscheint Englisch.

1. In QGIS unter **Erweiterungen verwalten und installieren** die ZIP-Datei installieren und die Erweiterung aktivieren.
2. Für den ersten Test die mitgelieferte Datei **example.geojson** als Vektorlayer laden. Sie enthält ein offenes und ein geschlossenes Paar im KBS EPSG:25832. Die Koordinaten sind frei erfunden.
3. Im Menü **Vektor** den **Hachure Designer** starten. Ohne Auswahl werden alle Paare verarbeitet. Für das Testbeispiel **Automatisch je Paar**, **Schraffen und Böschungsflächen** und temporäre Ausgabe wählen.
4. Zum Vergleich die Variation auf 0 setzen oder die Breite unten auf 0 reduzieren, um spitz zulaufende Schraffen zu erzeugen. Die kurze Schraffe wird als Anteil der lokalen Böschungsbreite angegeben.

| Werkzeugleiste · Toolbar | Menü · Menu |
|---|---|
| ![Hachure Designer](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_6.png) | ![Vektor → Hachure Designer → Hachure Designer](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_7.png) |

### Kanten vorbereiten

| Feld | Inhalt |
|---|---|
| `typ` | Text. `ok` für die Oberkante, `uk` für die Unterkante |
| `klasse` | Ersatzfeld, das nur bei fehlendem Feld `typ` gelesen wird |

Groß- und Kleinschreibung sowie Leerzeichen am Rand der Werte spielen keine Rolle.

Eigene Daten brauchen ein projiziertes KBS mit Metern. Beide Kanten liegen als separate Objekte im gleichen Layer. Alternativ zwei ineinanderliegende Polygone ohne Löcher verwenden. Bei dicht benachbarten Kanten jeweils ein Paar auswählen. Eingaben vor dem Erzeugen speichern, damit die Objekt-IDs stabil bleiben.

Bei verknüpfter Ausgabe schützt **Nur ergänzen** bestehende Paare. Ohne Haken werden bearbeitete Paare einschließlich manueller Korrekturen ersetzt. Nach dem Aktualisieren Layeränderungen speichern. Temporäre Ergebnisse vor dem Schließen exportieren.

### Auswahl und Ausgabe

| Einstellung | Wirkung |
|---|---|
| Abstand (m) | Zielabstand der Schraffen entlang der Oberkante |
| Kurze Schraffe (%) | Anteil der örtlichen Böschungsbreite |
| Breite an OK / Breite unten (m) | Breite am Ansatz und am Ende der Schraffe |
| Zufall unten (± %) | Variation der Endbreite |
| Ringschluss bis (m) | Toleranz für das Schließen von Linienenden |
| Variation oben und Abstand (%) | Variation von Ansatzbreite, Abstand und Länge kurzer Schraffen |


**Ein Werkzeug für alle Ausgaben.** Kantenlayer wählen, **Kanten in der Karte auswählen** anklicken und ein Rechteck über OK und UK ziehen. Die Auswahl wird im offenen Dialog angezeigt. Unter **Erzeugen** Schraffen, Flächen oder beides wählen. **Anwenden** lässt das Fenster für das nächste Paar offen. **OK** verarbeitet die Auswahl und schließt das Fenster. Ohne Auswahl werden alle Paare verarbeitet.

**Nur Böschungsflächen aus vorhandenen Schraffen** – Im verknüpften Schraffenlayer eine oder mehrere Schraffen auswählen. Pro Kantenpaar entsteht eine vollständige Fläche. Ohne Auswahl werden alle Schraffen dieses Layers berücksichtigt. Der ursprüngliche Kantenlayer muss geladen sein. Alternativ direkt OK und UK im Kantenlayer auswählen. Füllfarbe, Deckkraft und Umrandung einstellen und bestätigen. Die Schraffen bleiben unverändert.

| Kanten und Ausgabe · Edges and output | Flächenstil · Area style |
|---|---|
| ![Dialog für Kantenpaar und Schraffen](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_4.png) | ![Grüne Füllung mit 45 Prozent Deckkraft und gestricheltem Rand](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_3.png) |

Die Dialogbilder zeigen eine individuelle Einstellung. Bei **100 %** für die kurze Schraffe wird die volle Breite angestrebt. Negative Objekt-IDs können vor dem Speichern auftreten. Für spätere Aktualisierungen die Kanten zuerst speichern.

### Böschungsflächen

**Erzeugen** bietet nur Schraffen (Standard), beides oder nur Böschungsflächen. Für die nachträgliche Färbung die ursprünglichen Kanten auswählen und **Nur Böschungsflächen** wählen. Das funktioniert auch ohne vorhandene Schraffen. Offene Kanten werden an den Enden verbunden. Bei geschlossenen Ringen bleibt die Mitte frei.

Mit **Füllfarbe, Deckkraft und Umrandung** die Darstellung wählen. Die Felder **farbe** (#RRGGBB), **deckkraft** (0 bis 100) und **rand** (no, solid, dash) sind je Fläche editierbar. Der Standard ist Ocker mit 35 % Deckkraft ohne Rand.

**Wie Schraffenausgabe** legt die Flächen temporär oder als eigene Tabelle **Top_Boeschungsflaechen** im selben GeoPackage an. **Neue Tabelle in GeoPackage** erlaubt auch die Wahl einer bestehenden Datei. Gleichnamige Tabellen werden abgelehnt. Zum Ergänzen den verknüpften Layer verwenden und das Projekt für die Verknüpfung speichern. **Nur ergänzen** wirkt für beide Ausgaben separat. Für eine neue Farbe bei bestehenden Flächen nur die gewünschten Kanten auswählen, **Nur Böschungsflächen** wählen und den Haken bei **Nur ergänzen** entfernen. Die ausgewählten Flächen werden aus den Kanten neu aufgebaut und manuelle Änderungen an diesen Flächen gehen verloren.

![Schraffen entlang einer gebogenen Böschung mit Detailansicht](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_5.png)

*Gebogene Böschung auf einer historischen Karte · Curved slope on a historical map.*

### Fehler eingrenzen

- Bei unerwarteten Zuordnungen genau eine OK und eine UK auswählen. Ohne Auswahl verarbeitet das Werkzeug alle passenden Objekte.
- Wenn ein Streifen ungültig ist, Selbstschnitte, sich kreuzende Kanten und die Lage der Endpunkte prüfen. Für kurze offene Linien bei Bedarf **Offene Linien** vorgeben.
- Bei geänderten Kanten die Schraffen aktualisieren oder die ursprünglichen Kanten als Eingabe wählen. Sehr lange Abschnitte bei entsprechender Meldung aufteilen.

## English

### Development and AI assistance

Nils Schneekloth developed Hachure Designer for **WebGIS Eiderkanal**, an independent private project, in collaboration with **ChatGPT (OpenAI)**. Nils designed the workflow, defined the cartographic requirements, tested the tool in practice and evaluated the results. ChatGPT generated the code and helped write the documentation.

**Experimental release 0.4.5** · WebGIS Eiderkanal

**New in 0.4.2** Updated bilingual documentation and development credits. The code is unchanged from 0.4.1.

**Since 0.4.1** Variation is derived separately for each stroke and property. Existing geometries stay unchanged. Regenerating with variation may produce a different pattern from 0.4.0.

### Requirements and tests

| QGIS Desktop on Windows 11 | Python | Qt | Automated test |
|---|---|---|---|
| 3.44.15 Solothurn | 3.12.15 | 5.15.13 | passed |
| 4.2.3 Belém do Pará | 3.12.15 | 6.11.0 | passed |

The metadata declares versions 3.34–4.99. Only the two installations above were tested. Linux and macOS remain untested.

QGIS Desktop with Python support provides PyQGIS, Qt via `qgis.PyQt` and the Python standard library. GeoPackage output uses the bundled GDAL/OGR driver and `sqlite3`. No additional plugins, pip packages, accounts or web services are required.

The automated test uses the real dialog with a simulated host interface and API selections. It exercises two consecutive pairs, Apply and OK, temporary layers, reopening, source removal and plugin unload. With both outputs selected and default geometry settings, the example produces 74 hachures and two areas. The test writes both tables to one GeoPackage, checks feature counts and area validity and detects a duplicate table name. Mouse interaction and installation through the plugin manager require separate manual testing.

### Quick start

For manual installation use **Hachure-Designer-0.4.5.zip**. The GitHub source archive has a different layout.

Hachure Designer generates editable polygons between crest and toe edges. It alternates long and short hachures and supports repeatable variation for historical cartography.

1. Open **Manage and Install Plugins** in QGIS, choose **Install from ZIP** and enable the plugin.
2. Load **example.geojson** as a vector layer. It contains synthetic open and closed pairs in EPSG:25832.
3. Open **Vector** and start **Hachure Designer**. Leave all features unselected and choose **Automatic per pair**, **Hachures and slope areas** and temporary output.
4. Try zero variation for a regular pattern or zero tip width for pointed ends. Short length is a percentage of the local slope width.

The interface uses German when QGIS is set to German and English otherwise.

| Toolbar | Vector menu |
|---|---|
| ![Hachure Designer toolbar icon](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_6.png) | ![Vector → Hachure Designer → Hachure Designer](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_7.png) |

### Prepare the edges

| Field | Contents |
|---|---|
| `typ` | Text. Use `ok` for the crest and `uk` for the toe. |
| `klasse` | Fallback field used only when `typ` is absent. |


Use a projected layer in metres. Store both edges as separate features in the same layer. Values are case-insensitive and surrounding spaces are ignored. Two nested polygons without holes are also supported. Select one pair at a time for closely spaced slopes. Save source edits first to keep feature IDs stable.

For a linked output, **Append only** preserves existing pairs. Clearing it replaces processed pairs including manual changes. Save layer edits after updating. Export temporary results before closing the project.

### Selection and output

| Setting | Effect |
|---|---|
| Spacing (m) | Target distance between hachures along the crest |
| Short hachure (%) | Fraction of the local slope width |
| Crest width / Tip width (m) | Width at the start and end of the stroke |
| Tip variation (± %) | Variation in tip width |
| Ring closure tolerance (m) | Maximum gap for closing line ends |
| Crest, spacing and length variation (%) | Variation in crest width, spacing and short stroke length |


**One tool for all outputs.** Choose the edge layer and click **Select edges on map**. Drag a rectangle over both edges. The dialog shows the current selection. Choose hachures, areas or both. **Apply** keeps the window open for the next pair. **OK** processes the selection and closes the window. An empty selection uses all pairs.

**Slope areas from existing hachures** – Select hachures in the linked output layer, or clear the selection to use all its hachures. Each pair produces one complete area using the original loaded edges. Alternatively select crest and toe in the edge layer. Choose colour, opacity and outline. Hachures remain unchanged.

| Edges and output | Area style |
|---|---|
| ![Selected pair and hachure settings](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_4.png) | ![Green fill at 45% opacity with a dashed outline](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_3.png) |

The dialog screenshots above show custom settings. At 100% short length, both types aim to span the full width. Negative IDs may be temporary. Save edges before generating persistent outputs.

### Slope areas

Choose hachures only (default), both, or areas only. To add colour later, select the original edge pairs and choose **Slope areas only**. Open ends are connected. Nested rings leave a hole. The fill defaults to ochre at 35% opacity without an outline. Edit **farbe** (#RRGGBB), **deckkraft** (0 to 100) and **rand** (no, solid, dash) per feature.

**Same as hachure output** creates a temporary layer or adds a separate **Top_Boeschungsflaechen** table to the same GeoPackage. New tables can also be added to existing files. Name conflicts are rejected. Save the project to retain output links. Append only applies independently to each linked output. To restyle selected pairs, choose areas only and disable append only. This rebuilds matching areas from the edges and replaces manual corrections to those areas.

![Hachures along a curved slope on a historical map, with detail inset](https://github.com/Nils-Sch/QGIS-Boeschungsschraffen/raw/v0.4.2/HD040_5.png)

### Troubleshooting

- If pairing is ambiguous, select one crest and one toe. An empty selection processes all matching features.
- For invalid strips check self-intersections, crossing edges and endpoints. Choose **Open lines** for short open edges if needed.
- If source edges changed, update the hachures or choose the original edges as input. Split very long sections if prompted.

## Lizenz · License

GNU General Public License v3.0 · [LICENSE](LICENSE)
