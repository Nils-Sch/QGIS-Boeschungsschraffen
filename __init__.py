# SPDX-License-Identifier: GPL-3.0
from qgis.core import Qgis, QgsApplication

from qgis.core import QgsGeometry as G, QgsPointXY as P, QgsVectorLayer, QgsFeature, QgsProject, QgsUnitTypes, QgsFillSymbol, QgsVectorFileWriter
from math import ceil
import bisect
import os
import hashlib
import json
from qgis.core import QgsSettings

STYLE_KEY = 'plugins/boeschungsschraffen/style_v1'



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

def edges(layer, all_pairs=False, errors=None):
    from qgis.core import QgsFeatureRequest
    name = field(layer)

    def kind(f):
        return str(f[name]).strip().lower()

    def available():
        req = QgsFeatureRequest().setFilterExpression(f'''lower(trim("{name}")) IN ('ok','uk')''')
        return list(layer.getFeatures(req))
    picked = not all_pairs and layer.selectedFeatureCount() > 0
    fs = list(layer.getSelectedFeatures()) if picked else available()
    if picked and errors is not None:
        for f in fs:
            if kind(f) not in ('ok', 'uk'):
                errors[f.id()] = tr('Typ muss OK oder UK sein.', 'Expected OK or UK.')
    fs = [f for f in fs if kind(f) in ('ok', 'uk')]
    if len(fs) == 1 and not errors and layer.geometryType() == Qgis.GeometryType.Polygon and picked:
        a = fs[0]
        g = a.geometry()
        matches = [f for f in available() if kind(f) != kind(a) and (g.contains(f.geometry()) or f.geometry().contains(g))]
        if len(matches) == 1:
            fs.extend(matches)
        elif errors is not None:
            errors[a.id()] = tr('Kein eindeutiges Gegenstück.', 'No unique match.')
            return []
        else:
            raise ValueError(tr('Kein eindeutiges Gegenstück. Bitte OK und UK gemeinsam auswählen.', 'No unique match. Select both the crest and toe.'))
    return fs

def cautious_pairs(features, name, errors):
    """Match reciprocal nearest neighbours before checking edge roles."""
    from math import isclose, isfinite
    nearest = {}
    def consider(i, j, distance):
        old = nearest.get(i)
        if old is None or distance < old[0] and not isclose(distance, old[0], abs_tol=1e-8):
            nearest[i] = distance, j
        elif isclose(distance, old[0], abs_tol=1e-8):
            nearest[i] = old[0], None

    edges_by_id = {f.id(): f for f in features}
    shapes = {}
    for i, f in edges_by_id.items():
        g = f.geometry()
        if g.isEmpty():
            errors[i] = tr('Leere Kante.', 'Empty edge.')
            continue
        if g.type() == Qgis.GeometryType.Polygon:
            g = G(g.constGet().boundary())
        for j, other in shapes.items():
            distance = g.hausdorffDistance(other)
            if isfinite(distance) and distance >= 0:
                consider(i, j, distance)
                consider(j, i, distance)
        shapes[i] = g
    for i in shapes:
        j = nearest.get(i, (None, None))[1]
        if j is None or nearest[j][1] != i:
            errors[i] = tr('Gegenstück fehlt oder ist mehrdeutig.', 'Missing or ambiguous match.')
        elif i < j:
            a, b = edges_by_id[i], edges_by_id[j]
            if str(a[name]).strip().lower() == 'uk':
                a, b = b, a
            if str(a[name]).strip().lower() == str(b[name]).strip().lower():
                errors[i] = errors[j] = tr('Zwei OK oder zwei UK.', 'Two crests or two toes.')
            else:
                yield a, b, None


class NoValidPairs(ValueError):
    pass


def build(layer, spacing=2.5, short=0.52, width=0.76, tol=1.1, variation=0.08, bottom=0.17, jitter=0, mode=0, all_pairs=False, zones=None, only=False, pairs=None, errors=None):
    if layer.crs().mapUnits() != QgsUnitTypes.DistanceMeters or not field(layer):
        raise ValueError(tr('Meter-KBS und Feld typ oder klasse (ok/uk) erforderlich.', 'Use a metric CRS and a typ or klasse field with ok and uk values.'))
    fs = edges(layer, all_pairs, errors) if pairs is None else []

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
    if pairs is None and errors is None and (not ok or len(ok) != len(uk) or len(fs) != 2 * len(ok)):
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
    def process_pair(f, h, expected, before):
        a, b = points(f), points(h)
        zone = None
        if errors is not None and mode == 0:
            closed = [v[0].distance(v[-1]) <= min(tol, line(v).length() / 10) for v in (a, b)]
            if closed[0] != closed[1]:
                raise ValueError(tr('Eine Kante geschlossen, die andere offen.', 'One closed edge and one open edge.'))
        pair = hashlib.sha256(bytes(f.geometry().asWkb()) + bytes(h.geometry().asWkb())).hexdigest()
        if expected is not None and pair != expected:
            raise ValueError(tr('Kanten wurden geändert. Bitte Schraffen aktualisieren oder den Kantenlayer wählen.',
                                'Edges changed. Update hachures or choose the edge layer.'))
        if zones is not None:
            zone = prepare(a, b, tol, mode)[2]
            if zone.isEmpty() or not zone.isGeosValid():
                raise ValueError(tr("Ungültige Fläche.", "Invalid area."))
        if only:
            return pair, zone
        for geom, i, size in generate(a, b, spacing, short, width, tol, variation, bottom, jitter, mode):
            rec = QgsFeature(dest.fields())
            rec.setAttributes([f.id(), h.id(), i + 1, 'kurz' if i % 2 else 'lang', size, pair])
            rec.setGeometry(geom)
            records.append(rec)
        if len(records) == before:
            raise ValueError(tr('Keine passenden Schraffen.', 'No matching hachures.'))
        return pair, zone

    if pairs is None:
        pairs = matched() if errors is None else cautious_pairs(fs, field(layer), errors)
    for f, h, expected in pairs:
        before = len(records)
        try:
            signature, zone = process_pair(f, h, expected, before)
        except (ValueError, ZeroDivisionError, OverflowError) as exc:
            del records[before:]
            if errors is None:
                raise
            errors[f.id()] = errors[h.id()] = str(exc)
            continue
        if zones is not None:
            zones.append((f.id(), h.id(), signature, zone))
    if not records and not zones:
        raise NoValidPairs(tr('Keine gültigen Paare. Ausgabe unverändert.', 'No valid pairs. Output unchanged.'))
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

        from .remove import RemoveTool, TITLE
        self.remove_tool = RemoveTool(self.iface)
        self.erase = QAction(QIcon(os.path.join(os.path.dirname(__file__), 'remove.svg')), TITLE, self.iface.mainWindow())
        self.erase.setCheckable(True)
        self.remove_tool.setAction(self.erase)
        self.erase.triggered.connect(self.toggle_remove)
        self.iface.addToolBarIcon(self.erase)
        self.iface.addPluginToVectorMenu('Hachure Designer', self.erase)
        self.dialog = None

    def toggle_remove(self, checked):
        if checked:
            self.iface.mapCanvas().setMapTool(self.remove_tool)
            self.iface.messageBar().pushInfo(self.erase.text(), tr('Fläche oder Schraffe anklicken. Esc beendet das Werkzeug.',
                                                                 'Click an area or hachure. Press Esc to exit.'))
        else:
            self.iface.actionPan().trigger()

    def launch(self, checked=False):
        if self.iface.mapCanvas().mapTool() == self.remove_tool:
            self.iface.actionPan().trigger()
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
        self.iface.mapCanvas().unsetMapTool(self.remove_tool)
        self.iface.removeToolBarIcon(self.erase)
        self.iface.removePluginVectorMenu('Hachure Designer', self.erase)
        self.erase.deleteLater()
        self.remove_tool.deleteLater()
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
        from qgis.PyQt.QtGui import QColor
        from qgis.PyQt.QtWidgets import QHBoxLayout
        def snapshot():
            return [[box.value() for box in boxes], mode.currentIndex(), d.edge_product, list(style.style())]

        def restore(data):
            values, shape, output, fill = data
            color, opacity, outline = fill
            if (len(values) != len(boxes) or not all(type(v) in (float, int) and box.minimum() <= v <= box.maximum()
                    for box, v in zip(boxes, values)) or type(shape) != int or type(output) != int
                    or shape not in range(3) or output not in range(3) or not isinstance(color, str)
                    or not QColor(color).isValid() or type(opacity) != int or not 0 <= opacity <= 100
                    or outline not in ('no', 'solid', 'dash')):
                raise ValueError('Invalid style')
            for box, value in zip(boxes, values):
                box.setValue(value)
            mode.setCurrentIndex(shape)
            d.edge_product = output
            if current()[1] is None:
                product.setCurrentIndex(output)
            style.color.setColor(QColor(color))
            style.opacity.setValue(opacity)
            style.outline.setCurrentIndex(('no', 'solid', 'dash').index(outline))

        d.edge_product = 0
        defaults = snapshot()
        try:
            restore(json.loads(QgsSettings().value(STYLE_KEY, 'null')))
        except (ValueError, TypeError):
            pass

        def save_style():
            settings = QgsSettings()
            settings.setValue(STYLE_KEY, json.dumps(snapshot()))
            settings.sync()
            self.iface.messageBar().pushInfo('Hachure Designer', tr('Stil im QGIS-Profil gespeichert.', 'Style saved in QGIS profile.'))

        row = QHBoxLayout()
        for key, title, action in [
                ('saveStyle', tr('Stil als Standard speichern', 'Save style as default'), save_style),
                ('resetStyle', tr('Werkseinstellungen laden', 'Load factory defaults'), lambda: restore(defaults))]:
            control = QPushButton(title)
            control.setObjectName(key)
            control.setAutoDefault(False)
            control.clicked.connect(action)
            row.addWidget(control)
        form.addRow(row)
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
        skip = QCheckBox(tr('Fehlerhafte Böschungen ignorieren und markieren', 'Skip and select faulty slopes'))
        skip.setObjectName('skipErrors')
        skip.setToolTip(tr('Fehler werden pink hervorgehoben. Die Auswahl bleibt erhalten.',
                           'Errors are highlighted in pink. The selection stays unchanged.'))
        from qgis.gui import QgsRubberBand
        canvas = self.iface.mapCanvas()
        bands = []
        report = QLabel()
        report.setWordWrap(True)
        report.setObjectName('errorReport')
        report.hide()
        select_bad = QPushButton(tr('Nur Fehlerkanten auswählen', 'Select only faulty edges'))
        select_bad.setObjectName('selectErrors')
        select_bad.setAutoDefault(False)
        select_bad.hide()
        bad_ids = []

        def clear_marks(*args):
            while bands:
                band = bands.pop()
                band.hide()
                canvas.scene().removeItem(band)
            bad_ids.clear()
            report.hide()
            select_bad.hide()
            info.setToolTip('')

        def select_errors():
            layer = current()[0]
            ids = [i for i in bad_ids if layer.getFeature(i).isValid()]
            if ids:
                self.iface.setActiveLayer(layer)
                layer.selectByIds(ids)

        select_bad.clicked.connect(select_errors)
        source.currentIndexChanged.connect(clear_marks)
        skip.toggled.connect(clear_marks)
        form.addRow(report)
        form.addRow(select_bad)
        form.addRow(skip)
        form.addRow(addonly)
        form.addRow(QLabel(tr('Aktualisieren ersetzt die bearbeiteten Paare. Andere bleiben erhalten.', 'Updating replaces processed pairs and keeps all others.')))
        flags = QDialogButtonBox.StandardButton
        btn = QDialogButtonBox(flags.Ok | flags.Apply | flags.Cancel)
        btn.rejected.connect(d.reject)
        form.addRow(btn)

        def process(close):
            layer, hatches = current()
            errors = {} if skip.isChecked() else None

            clear_marks()

            def mark_errors(result):
                if not errors:
                    return
                shapes = []
                for i in errors:
                    feature = layer.getFeature(i)
                    if not feature.isValid():
                        continue
                    bad_ids.append(i)
                    g = feature.geometry()
                    if g.isEmpty():
                        continue
                    if g.type() == Qgis.GeometryType.Polygon:
                        g = G(g.constGet().boundary())
                    if not g.isEmpty():
                        shapes.append(g)
                if shapes:
                    for width, color in [(9, '#ffffff'), (5, '#ff007f')]:
                        band = QgsRubberBand(canvas, Qgis.GeometryType.Line)
                        bands.append(band)
                        band.setData(0, 'faultyEdges')
                        band.setColor(QColor(color))
                        band.setWidth(width)
                        band.setZValue(10000 - width)
                        for index, shape in enumerate(shapes):
                            band.addGeometry(shape, layer, index == len(shapes) - 1)
                        band.show()
                select_bad.setVisible(bool(bad_ids))
                groups = {}
                for i, reason in errors.items():
                    groups.setdefault(reason, []).append(str(i))
                details = '\n'.join(reason + '  (FID ' + ', '.join(keys) + ')' for reason, keys in groups.items())
                summary = result + tr(f' · {len(bad_ids)} Fehlerkanten (pink)', f' · {len(bad_ids)} faulty edges (pink)')
                report.setText(summary + '\n' + details[:120])
                report.setToolTip(details)
                report.show()
                self.iface.messageBar().pushWarning('Hachure Designer', summary + ' · ' + details[:400])
                info.setToolTip(details)

            a, b, c, foot, jitter, e, h = [box.value() for box in boxes]
            try:
                zones = [] if area.isEnabled() else None
                out = build(layer, a, b / 100, c, e, h / 100, foot, jitter / 100,
                            mode.currentIndex(), zones=zones, only=not target.isEnabled(),
                            pairs=areas.linked_pairs(layer, hatches, errors) if hatches is not None else None, errors=errors)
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
                if errors:
                    mark_errors(' · '.join(messages))
                else:
                    self.iface.messageBar().pushInfo('Hachure Designer', ' · '.join(messages))
                if close and not errors:
                    d.accept()
                else:
                    refresh()
                    describe()
            except NoValidPairs as exc:
                if errors:
                    mark_errors(str(exc))
                else:
                    QMessageBox.warning(d, 'Hachure Designer', str(exc))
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
            clear_marks()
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
