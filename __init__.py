# SPDX-License-Identifier: GPL-3.0
from qgis.core import Qgis, QgsApplication

from qgis.core import QgsGeometry as G, QgsPointXY as P, QgsVectorLayer, QgsFeature, QgsProject, QgsUnitTypes, QgsFillSymbol, QgsVectorFileWriter
from math import ceil
import bisect
import os
import hashlib


def tr(de, en):
    return de if QgsApplication.locale().lower().startswith('de') else en
def line(a):
    return G.fromPolylineXY(a)

def ring(a):
    return G.fromPolygonXY([a + [a[0]]])

def prepare(a, b, tol, mode=0):
    """Orient the edges and build the clipping strip. Start rings on a straight segment."""
    gaps = [p[0].distance(p[-1]) for p in (a, b)]
    closed = [d <= min(tol, line(p).length() / 10) for d, p in zip(gaps, (a, b))]
    if mode == 1:
        closed = [False, False]
    elif mode == 2:
        if max(gaps) > tol:
            raise ValueError(tr(f'Ringlücken OK {gaps[0]:.3f} m, UK {gaps[1]:.3f} m. Toleranz {tol:.2f} m.', f'Ring gaps OK {gaps[0]:.3f} m, UK {gaps[1]:.3f} m. Tolerance {tol:.2f} m.'))
        closed = [True, True]
    elif not all(closed):
        closed = [False, False]
    if not all(closed) and min(gaps) < 1e-08:
        raise ValueError(tr(f'Offene Linien erwartet. Lücken OK {gaps[0]:.3f} m, UK {gaps[1]:.3f} m. Ringschluss prüfen.', f'Expected open lines. Gaps OK {gaps[0]:.3f} m, UK {gaps[1]:.3f} m. Check ring closure.'))
    if all(closed):
        a, b = [p[:-1] if p[0] == p[-1] else p for p in (a, b)]

        def sign(p):
            return sum(((q.x() - r.x()) * (q.y() + r.y()) for q, r in zip(p, p[1:] + p[:1])))
        if sign(a) * sign(b) < 0:
            b = b[::-1]
        x, y = (ring(a), ring(b))
        if not (x.contains(y) or y.contains(x)):
            raise ValueError(tr('Ringe nicht ineinander.', 'The rings must be nested.'))
        zone = x.symDifference(y)
        i = max(range(len(a)), key=lambda i: a[i - 1].distance(a[i]))
        p = P(a[i - 1] + (a[i] - a[i - 1]) * 0.5)
        a = [p] + a[i:] + a[:i] + [p]
        _, q, k, _ = line(b + [b[0]]).closestSegmentWithContext(p)
        b = [q] + b[k:] + b[:k] + [q]
    else:
        if a[0].distance(b[0]) + a[-1].distance(b[-1]) > a[0].distance(b[-1]) + a[-1].distance(b[0]):
            b = b[::-1]
        zone = ring(a + b[::-1])
    if not zone.isGeosValid() or zone.area() <= 0 or line(a).crosses(line(b)):
        raise ValueError(tr('Ungültiger Streifen. Kanten und Enden prüfen.', 'Invalid strip. Check edges and endpoints.'))
    return (line(a), line(b), zone, all(closed))

def match(a, b, step):
    """Align sampled arc lengths by dynamic programming with monotone backtracking."""
    n, m = [max(4, ceil(c.length() / step)) for c in (a, b)]
    if n * m > 3500000:
        raise ValueError(tr('Bitte kürzere Abschnitte wählen.', 'Please use shorter sections.'))
    da, db = (a.length() / n, b.length() / m)

    def samples(g, h, k):
        return [g.interpolate(min(g.length(), i * h)).asPoint() for i in range(k + 1)]
    A, B = (samples(a, da, n), samples(b, db, m))
    prev = [float('inf')] * (m + 2)
    back = []
    for i, p in enumerate(A):
        row = [float('inf')] * (m + 2)
        moves = bytearray(m + 1)
        for j, q in enumerate(B):
            cost = p.sqrDist(q)
            v = prev[j - 1] + 2 * cost
            u = min(prev[j], row[j - 1]) + cost + step ** 2
            if u < v:
                v = u
                moves[j] = 1 if prev[j] < row[j - 1] else 2
            row[j] = v if i + j else 0
        prev = row
        back.append(moves)
    i, j = (n, m)
    path = []
    while i + j:
        path.append(((i * da + j * db) / 2, i * da))
        move = back[i][j]
        i -= move != 2
        j -= move != 1
    path.append((0.0, 0.0))
    return list(zip(*reversed(path)))

def generate(a, b, spacing, short, width, tol, variation, bottom=0.17, jitter=0, mode=0):
    """Build tapered polygons with deterministic variation and clip them to the slope."""
    a, b, zone, loop = prepare(a, b, tol, mode)
    u, v = match(a, b, max(0.5, spacing / 3))
    total = u[-1]
    count = max(2, 2 * round(total / spacing / 2))
    pitch = total / count

    def station(t):
        if t < 0:
            return -station(-t)
        if t > total:
            return 2 * v[-1] - station(2 * total - t)
        k = max(1, bisect.bisect_left(u, t))
        return v[k - 1] + (v[k] - v[k - 1]) * (t - u[k - 1]) / (u[k] - u[k - 1])
    def offset(index, channel):
        """Stable cartographic variation in [-1, 1], independent for each property."""
        key = f'{index}/{channel}'.encode('ascii')
        sample = hashlib.sha256(key).digest()[:4]
        return 2.0 * int.from_bytes(sample, 'big') / 4294967295.0 - 1.0
    used = []
    for i in range(count):
        t = pitch * (i + 0.5 + variation * offset(i, 'spacing'))
        s = sum((station(t + j * min(pitch, total / 10) * 0.45) for j in range(-4, 5))) / 9
        s = 0.93 * s + 0.07 * t * a.length() / total
        p = a.interpolate(s).asPoint()
        q = b.interpolate(2 * t - s).asPoint()
        size = p.distance(q)
        if size < 0.05:
            continue
        fraction = short * (1 + variation * offset(i, 'length')) if i % 2 else 1
        end = P(p + (q - p) * min(1, fraction))
        dx, dy = ((q.x() - p.x()) / size, (q.y() - p.y()) / size)
        ds = (station(t + pitch * 0.45) - station(t - pitch * 0.45)) / 0.9
        w = min(width * 0.5 * (1 + variation * offset(i, 'width')), max(0.16, ds * 0.35))

        def side(pt, r):
            return P(pt.x() - dy * r, pt.y() + dx * r)
        foot = bottom * 0.5 * (1 + jitter * offset(i, 'tip'))
        tips = [side(end, foot), side(end, -foot)] if foot > 0 else [end]
        geom = ring([side(p, w), *tips, side(p, -w)]).intersection(zone)
        if geom.isEmpty() or geom.area() < 0.001:
            continue
        if geom.isMultipart():
            geom = max(geom.asGeometryCollection(), key=lambda g: g.area())
        if geom.distance(G.fromPointXY(p)) > 0.001:
            continue
        if any((geom.boundingBox().intersects(g.boundingBox()) and geom.intersects(g) for g in used)):
            continue
        used.append(geom)
        yield (geom, i, size)

def field(layer):
    return next((n for n in ('typ', 'klasse') if layer.fields().indexOf(n) >= 0), None)

def edges(layer, all_pairs=False):
    from qgis.core import QgsFeatureRequest
    name = field(layer)

    def kind(f):
        return str(f[name]).strip().lower()

    def available():
        req = QgsFeatureRequest().setFilterExpression(f'''lower(trim("{name}")) IN ('ok','uk')''')
        return list(layer.getFeatures(req))
    picked = not all_pairs and layer.selectedFeatureCount() > 0
    fs = list(layer.getSelectedFeatures()) if picked else available()
    fs = [f for f in fs if kind(f) in ('ok', 'uk')]
    if len(fs) == 1 and layer.geometryType() == Qgis.GeometryType.Polygon and picked:
        a = fs[0]
        g = a.geometry()
        matches = [f for f in available() if kind(f) != kind(a) and (g.contains(f.geometry()) or f.geometry().contains(g))]
        if len(matches) == 1:
            fs.extend(matches)
        else:
            raise ValueError(tr('Kein eindeutiges Gegenstück. Bitte OK und UK gemeinsam auswählen.', 'No unique match. Select both the crest and toe.'))
    return fs

def build(layer, spacing=2.5, short=0.52, width=0.76, tol=1.1, variation=0.08, bottom=0.17, jitter=0, mode=0, all_pairs=False, zones=None, only=False, pairs=None):
    if layer.crs().mapUnits() != QgsUnitTypes.DistanceMeters or not field(layer):
        raise ValueError(tr('Meter-KBS und Feld typ oder klasse (ok/uk) erforderlich.', 'Use a metric CRS and a typ or klasse field with ok and uk values.'))
    fs = edges(layer, all_pairs) if pairs is None else []

    def points(f):
        g = f.geometry()
        if g.isEmpty():
            raise ValueError(tr('Leere Kante.', 'Empty edge.'))
        if g.isMultipart():
            parts = g.asGeometryCollection()
            if len(parts) != 1:
                raise ValueError(tr('Bitte je Kante nur einen zusammenhängenden Teil wählen.', 'Use one continuous part per edge.'))
            g = parts[0]
        if g.type() == Qgis.GeometryType.Polygon:
            rings = g.asPolygon()
            if len(rings) != 1:
                raise ValueError(tr('Bitte OK und UK als separate Polygone ohne Löcher wählen.', 'Select separate crest and toe polygons without holes.'))
            pts = rings[0]
        else:
            pts = g.asPolyline()
        if len(pts) < 2 or not line(pts).isSimple():
            raise ValueError(tr('Kanten auf Selbstschnitt prüfen.', 'Check the edges for self-intersections.'))
        return pts
    ok, uk = [[f for f in fs if str(f[field(layer)]).strip().lower() == t] for t in ('ok', 'uk')]
    if pairs is None and (not ok or len(ok) != len(uk) or len(fs) != 2 * len(ok)):
        raise ValueError(tr('Gleich viele OK und UK auswählen, bei Bedarf nur ein Paar.', 'Select equal numbers of crests and toes. Try one pair at a time.'))
    dest = QgsVectorLayer('Polygon?field=ok_id:long&field=uk_id:long&field=nr:integer&field=art:string&field=breite_m:double&field=paar:string(64)', tr('Böschungsschraffen', 'Slope hachures'), 'memory')
    dest.setCrs(layer.crs())
    records = []
    def matched():
        for f in ok:
            a = points(f)
            h = min(uk, key=lambda x: line(a).hausdorffDistance(line(points(x))))
            uk.remove(h)
            yield f, h, None
    for f, h, expected in (matched() if pairs is None else pairs):
        a = points(f)
        before = len(records)
        pair = hashlib.sha256(bytes(f.geometry().asWkb()) + bytes(h.geometry().asWkb())).hexdigest()
        if expected is not None and pair != expected:
            raise ValueError(tr('Kanten wurden geändert. Bitte Schraffen aktualisieren oder den Kantenlayer wählen.',
                                'Edges changed. Update hachures or choose the edge layer.'))
        if zones is not None:
            zone = prepare(a, points(h), tol, mode)[2]
            zones.append((f.id(), h.id(), pair, zone))
        if only:
            continue
        for geom, i, size in generate(a, points(h), spacing, short, width, tol, variation, bottom, jitter, mode):
            rec = QgsFeature(dest.fields())
            rec.setAttributes([f.id(), h.id(), i + 1, 'kurz' if i % 2 else 'lang', size, pair])
            rec.setGeometry(geom)
            records.append(rec)
        if len(records) == before:
            raise ValueError(tr('Keine passenden Schraffen.', 'No matching hachures.'))
    if only:
        return None
    if not dest.dataProvider().addFeatures(records)[0]:
        raise ValueError(tr('Schreibfehler', 'Write failed.'))
    dest.updateExtents()
    dest.renderer().setSymbol(QgsFillSymbol.createSimple({'color': '55,46,36,245', 'outline_style': 'no'}))
    return dest

def check_table(path, table):
    if os.path.exists(path):
        import sqlite3
        from pathlib import Path
        db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
        try:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='gpkg_contents'").fetchone():
                raise ValueError(tr('Kein GeoPackage.', 'Invalid GeoPackage.'))
            if db.execute("SELECT 1 FROM sqlite_master WHERE name=? COLLATE NOCASE", (table,)).fetchone():
                raise ValueError(tr(f'{table} existiert bereits. Andere Datei wählen oder verknüpften Layer verwenden.',
                                    f'{table} already exists. Choose another file or use the linked layer.'))
        finally:
            db.close()


def save(layer, path, table='Schraffen'):
    check_table(path, table)
    opt = QgsVectorFileWriter.SaveVectorOptions()
    opt.driverName = 'GPKG'
    opt.layerName = table
    if os.path.exists(path):
        opt.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    result = QgsVectorFileWriter.writeAsVectorFormatV3(layer, path, QgsProject.instance().transformContext(), opt)
    if result[0] != QgsVectorFileWriter.NoError:
        raise ValueError(str(result))
    out = QgsVectorLayer(path + '|layername=' + table, layer.name(), 'ogr')
    if not out.isValid() or out.featureCount() != layer.featureCount():
        raise ValueError(tr('Ausgabe unvollständig.', 'Incomplete output.'))
    out.setRenderer(layer.renderer().clone())
    out.saveStyleToDatabase('Historisch', layer.name(), True, '')
    return out

def update_output(dest, batch, append):
    if append:
        existing = list(dest.getFeatures())
        ids = {(r['ok_id'], r['uk_id']) for r in existing}
        hashes = {r['paar'] for r in existing}
        omit = [r.id() for r in batch.getFeatures()
                if (r['ok_id'], r['uk_id']) in ids or r['paar'] in hashes]
        if omit and not batch.dataProvider().deleteFeatures(omit):
            raise ValueError(tr('Filterfehler', 'Filtering failed.'))
    if batch.featureCount():
        merge(dest, batch)
    return batch.featureCount()


def merge(target, batch):
    """Replace matching pairs in a single undoable edit command. Leave saving to the user."""
    if target.crs() != batch.crs() or not set(batch.fields().names()).issubset(target.fields().names()):
        raise ValueError(tr('Ziel passt nicht zum Kantenlayer.', 'The target does not match the edge layer.'))
    features = list(batch.getFeatures())

    def ids(f):
        return (f['ok_id'], f['uk_id'])
    pairs = {ids(f) for f in features}
    keys = {f['paar'] for f in features}
    remove = [f.id() for f in target.getFeatures() if f['paar'] in keys or ids(f) in pairs]
    rows = []
    for f in features:
        row = QgsFeature(target.fields())
        for name in batch.fields().names():
            row[name] = f[name]
        row.setGeometry(f.geometry())
        rows.append(row)
    opened = not target.isEditable()
    if opened and (not target.startEditing()):
        raise ValueError(tr('Ziel ist schreibgeschützt.', 'The target is read-only.'))
    target.beginEditCommand(tr('Böschungsschraffen aktualisieren', 'Update slope hachures'))
    try:
        if remove and (not target.deleteFeatures(remove)):
            raise ValueError(tr('Ersetzen fehlgeschlagen.', 'Replacement failed.'))
        if not target.addFeatures(rows):
            raise ValueError(tr('Einfügen fehlgeschlagen.', 'Insertion failed.'))
    except Exception:
        target.destroyEditCommand()
        if opened:
            target.rollBack()
        raise
    target.endEditCommand()
    target.updateExtents()
    target.triggerRepaint()

def register(src, out):
    src.setCustomProperty('rd/schraffen', out.id())
    project = QgsProject.instance()
    project.addMapLayer(out)
    root = project.layerTreeRoot()
    if root.hasCustomLayerOrder():
        root.setCustomLayerOrder([out] + [candidate for candidate in root.customLayerOrder() if candidate != out])
    project.setDirty(True)
_live = set()

class Plugin:

    def __init__(self, iface):
        self.iface = iface

    def initGui(self):
        try:
            from qgis.PyQt.QtGui import QAction
        except ImportError:
            from qgis.PyQt.QtWidgets import QAction
        from qgis.PyQt.QtGui import QIcon
        self.action = QAction(QIcon(os.path.join(os.path.dirname(__file__), 'icon.svg')), 'Hachure Designer', self.iface.mainWindow())
        if self.action.icon().isNull():
            self.action.setIcon(QgsApplication.getThemeIcon('/mActionAddLine.svg'))
        self.action.setObjectName('RD_Schraffen')
        self.action.triggered.connect(self.launch)
        _live.add(self)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToVectorMenu('Hachure Designer', self.action)

        self.dialog = None

    def launch(self, checked=False):
        if self.dialog is not None:
            self.dialog.showNormal()
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        try:
            self.run()
        except Exception as exc:
            from qgis.PyQt.QtWidgets import QMessageBox
            QMessageBox.warning(self.iface.mainWindow(), tr('Schraffen', 'Hachures'), str(exc))

    def unload(self):
        _live.discard(self)
        self.action.triggered.disconnect(self.launch)
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginVectorMenu('Hachure Designer', self.action)

        if self.dialog is not None:
            self.dialog.reject()
        self.action.deleteLater()

    def run(self):
        from qgis.PyQt.QtWidgets import QDialog, QFormLayout, QDoubleSpinBox, QLabel, QDialogButtonBox, QFileDialog, QMessageBox, QCheckBox
        layer = self.iface.activeLayer()
        parent = self.iface.mainWindow()
        from qgis.PyQt.QtWidgets import QComboBox
        layers = [candidate for candidate in QgsProject.instance().mapLayers().values() if isinstance(candidate, QgsVectorLayer) and candidate.geometryType() in (Qgis.GeometryType.Line, Qgis.GeometryType.Polygon) and field(candidate)]
        if not layers:
            QMessageBox.information(parent, tr('Schraffen', 'Hachures'), tr('Linien- oder Polygonlayer mit Feld typ oder klasse laden.', 'Load a line or polygon layer with a typ or klasse field.'))
            return
        layers.sort(key=lambda candidate: (candidate != layer, not candidate.selectedFeatureCount(), candidate.name()))
        d = QDialog(parent)
        d.setWindowTitle('Hachure Designer')
        form = QFormLayout(d)
        source = QComboBox()
        source.setObjectName('inputLayer')
        inputs = [(src, None) for src in layers]
        for src in layers:
            linked = QgsProject.instance().mapLayer(str(src.customProperty('rd/schraffen', '')))
            if isinstance(linked, QgsVectorLayer) and {'ok_id','uk_id','paar','nr'} <= set(linked.fields().names()):
                inputs.append((src, linked))
        inputs.sort(key=lambda pair: (pair[1] or pair[0]) != layer)
        for src, linked in inputs:
            source.addItem(src.name() if linked is None else linked.name() + ' → ' + src.name())
        form.addRow(tr('Eingabe', 'Input'), source)
        from qgis.PyQt.QtWidgets import QPushButton
        pick = QPushButton()
        pick.setObjectName('pickEdges')
        form.addRow(pick)
        info = QLabel()
        info.setObjectName('selectionInfo')
        info.setWordWrap(True)
        form.addRow(info)

        def current():
            return inputs[source.currentIndex()]

        def describe(*args):
            src, linked = current()
            if linked is not None:
                n = linked.selectedFeatureCount()
                info.setText(str(n) + tr(' Schraffen ausgewählt', ' selected hachures') if n else
                             tr('Keine Auswahl – alle Schraffen', 'No selection – all hachures'))
                return
            try:
                if not src.selectedFeatureCount():
                    info.setText(tr('Keine Auswahl – alle OK/UK-Paare', 'No selection – all crest/toe pairs'))
                    return
                fs = edges(src)
                name = field(src)
                ok = sum(str(f[name]).strip().lower() == 'ok' for f in fs)
                uk = len(fs) - ok
                summary = ', '.join(str(f[name]).strip().upper() + ' ' + str(f.id()) for f in fs)
                if len(fs) > 4 or not fs:
                    summary = f'{ok} OK · {uk} UK'
                if not ok or ok != uk:
                    summary += tr(' – bitte OK und UK gemeinsam auswählen', ' – select both crest and toe')
                info.setText(summary)
            except ValueError as ex:
                info.setText(str(ex))

        def select_on_map():
            src, linked = current()
            self.iface.setActiveLayer(linked or src)
            self.iface.actionSelectRectangle().trigger()
            self.iface.mapCanvas().setFocus()

        pick.clicked.connect(select_on_map)
        mode = QComboBox()
        mode.addItems([tr('Automatisch je Paar', 'Automatic per pair'), tr('Offene Linien', 'Open lines'), tr('Geschlossene Ringe', 'Closed rings')])
        form.addRow(tr('Kantenform', 'Edge type'), mode)
        boxes = []
        for title, low, high, x in [(tr('Abstand (m)', 'Spacing (m)'), 0.1, 100, 2.5), (tr('Kurze Schraffe (%)', 'Short hachure (%)'), 10, 100, 52), (tr('Breite an OK (m)', 'Crest width (m)'), 0.02, 10, 0.76), (tr('Breite unten (m)', 'Tip width (m)'), 0, 10, 0.17), (tr('Zufall unten (± %)', 'Tip variation (± %)'), 0, 100, 0), (tr('Ringschluss bis (m)', 'Ring closure tolerance (m)'), 0, 10, 1.1), (tr('Variation oben und Abstand (%)', 'Crest, spacing and length variation (%)'), 0, 20, 8)]:
            box = QDoubleSpinBox()
            box.setRange(low, high)
            box.setSingleStep(0.01 if high <= 10 else 1)
            box.setValue(x)
            boxes.append(box)
            form.addRow(title, box)
        mode.currentIndexChanged.connect(lambda i: boxes[5].setEnabled(i != 1))
        project = QgsProject.instance()
        addonly = QCheckBox(tr('Nur ergänzen · vorhandene Paare beibehalten', 'Append only · keep existing pairs'))
        addonly.setChecked(True)
        from . import areas
        product = QComboBox()
        product.addItems([tr('Nur Schraffen', 'Hachures only'),
                          tr('Schraffen und Böschungsflächen', 'Hachures and slope areas'),
                          tr('Nur Böschungsflächen', 'Slope areas only')])
        form.addRow(tr('Erzeugen', 'Create'), product)
        target, area = QComboBox(), QComboBox()
        form.addRow(tr('Schraffen', 'Hachures'), target)
        form.addRow(tr('Flächen', 'Areas'), area)
        style = areas.Settings(d)
        button = QPushButton(tr('Füllfarbe, Deckkraft und Umrandung …', 'Fill colour, opacity and outline …'))
        button.clicked.connect(style.configure)
        form.addRow(button)

        def enable(*args):
            hatch = product.currentIndex() != 2
            fill = product.currentIndex() != 0
            target.setEnabled(hatch)
            area.setEnabled(fill)
            button.setEnabled(fill)
            for i, box in enumerate(boxes):
                box.setEnabled(mode.currentIndex() != 1 if i == 5 else hatch)
            addonly.setEnabled(any(combo.isEnabled() and project.mapLayer(str(combo.currentData()))
                                   for combo in (target, area)))

        def refresh(*args):
            src, linked = current()
            for combo, key in [(target, 'rd/schraffen'), (area, areas.LINK)]:
                combo.clear()
                existing = project.mapLayer(str(src.customProperty(key, '')))
                if existing:
                    combo.addItem(existing.name() + tr(' – aktualisieren', ' – update'), existing.id())
                if combo == area and product.currentIndex() == 1:
                    combo.addItem(tr('Wie Schraffenausgabe', 'Same as hachure output'), 'same')
                combo.addItem(tr('Neuer temporärer Layer', 'New temporary layer'), 'memory')
                combo.addItem(tr('Neue Tabelle in GeoPackage …', 'New table in GeoPackage …'), 'file')
            enable()

        target.currentIndexChanged.connect(enable)
        area.currentIndexChanged.connect(enable)
        def input_changed(*args):
            src, linked = current()
            pick.setText(tr('Kanten in der Karte auswählen', 'Select edges on map') if linked is None
                         else tr('Schraffen in der Karte auswählen', 'Select hachures on map'))
            product.setEnabled(linked is None)
            if linked is not None:
                product.setCurrentIndex(2)
            elif not getattr(d, 'edge_input', True):
                product.setCurrentIndex(d.edge_product)
            d.edge_input = linked is None
            refresh()
            describe()
        d.edge_product = 0
        source.currentIndexChanged.connect(input_changed)
        def change_product(*args):
            if product.isEnabled():
                d.edge_product = product.currentIndex()
            previous = target.currentData()
            refresh()
            if target.findData(previous) >= 0:
                target.setCurrentIndex(target.findData(previous))
        product.currentIndexChanged.connect(change_product)
        input_changed()
        form.addRow(addonly)
        form.addRow(QLabel(tr('Aktualisieren ersetzt die bearbeiteten Paare. Andere bleiben erhalten.', 'Updating replaces processed pairs and keeps all others.')))
        flags = QDialogButtonBox.StandardButton
        btn = QDialogButtonBox(flags.Ok | flags.Apply | flags.Cancel)
        btn.rejected.connect(d.reject)
        form.addRow(btn)

        def process(close):
            layer, hatches = current()
            a, b, c, foot, jitter, e, h = [box.value() for box in boxes]
            try:
                zones = [] if area.isEnabled() else None
                out = build(layer, a, b / 100, c, e, h / 100, foot, jitter / 100,
                            mode.currentIndex(), zones=zones, only=not target.isEnabled(),
                            pairs=areas.linked_pairs(layer, hatches) if hatches is not None else None)
                batches = []
                if out is not None:
                    batches.append((target.currentData(), out, 'Schraffen'))
                if zones is not None:
                    batches.append((area.currentData(), areas.make_layer(layer, zones, style.style()), areas.TABLE))
                above = project.mapLayer(str(layer.customProperty('rd/schraffen', '')))
                tasks = []
                path = None
                for choice, batch, table in batches:
                    if choice == 'same':
                        if not path and target.currentData() != 'memory' and above:
                            candidate = above.source().split('|')[0]
                            if candidate.lower().endswith('.gpkg'):
                                path = candidate
                            elif above.providerType() != 'memory':
                                raise ValueError(tr('Bitte ein Flächenziel wählen.', 'Choose an area destination.'))
                        choice = 'file' if path else 'memory'
                    if choice == 'file':
                        if not path or (table == areas.TABLE and area.currentData() == 'file'):
                            dialog = QFileDialog(parent, tr('GeoPackage wählen oder anlegen', 'Choose or create GeoPackage'),
                                                 project.homePath(), 'GeoPackage (*.gpkg)')
                            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
                            dialog.setOption(QFileDialog.Option.DontConfirmOverwrite)
                            dialog.setDefaultSuffix('gpkg')
                            if not dialog.exec():
                                break
                            path = dialog.selectedFiles()[0]
                            if not path.lower().endswith('.gpkg'):
                                path += '.gpkg'
                        check_table(path, table)
                    tasks.append((choice, batch, table, path))
                if len(tasks) != len(batches):
                    return
                messages = []
                for choice, batch, table, filename in tasks:
                    if choice in ('file', 'memory'):
                        dest = save(batch, filename, table) if choice == 'file' else batch
                        if table == areas.TABLE:
                            areas.register_area(layer, dest, above)
                        else:
                            register(layer, dest)
                        messages.append(f'{dest.name()} ({dest.featureCount()})')
                    else:
                        dest = project.mapLayer(choice)
                        count = update_output(dest, batch, addonly.isChecked())
                        text = tr('Änderungen speichern', 'save edits') if count else tr('unverändert', 'unchanged')
                        messages.append(f'{dest.name()} ({count}) – {text}')
                    if table == 'Schraffen':
                        above = dest
                self.iface.setActiveLayer(hatches if hatches is not None else layer)
                self.iface.messageBar().pushInfo('Hachure Designer', ' · '.join(messages))
                if close:
                    d.accept()
                else:
                    refresh()
                    describe()
            except Exception as exc:
                QMessageBox.warning(d, 'Hachure Designer', str(exc))

        btn.accepted.connect(lambda: process(True))
        btn.button(flags.Apply).clicked.connect(lambda: process(False))
        watched = {x.id(): x for pair in inputs for x in pair if x is not None}

        def removing(ids):
            if any(key in watched for key in ids):
                d.reject()
            else:
                for combo in (target, area):
                    for key in ids:
                        i = combo.findData(key)
                        if i >= 0:
                            combo.removeItem(i)

        def cleanup(*args):
            project.layersWillBeRemoved.disconnect(removing)
            for item in watched.values():
                item.selectionChanged.disconnect(describe)
            self.dialog = None
            d.deleteLater()

        for item in watched.values():
            item.selectionChanged.connect(describe)
        project.layersWillBeRemoved.connect(removing)
        d.finished.connect(cleanup)
        self.dialog = d
        d.show()

def classFactory(iface):
    return Plugin(iface)
