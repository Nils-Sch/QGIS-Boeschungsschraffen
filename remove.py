# SPDX-License-Identifier: GPL-3.0
import re
from qgis.core import QgsFeatureRequest, QgsGeometry, QgsProject, QgsVectorLayer, Qgis
from qgis.gui import QgsMapTool
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QMessageBox
from . import tr
from .areas import LINK

TITLE = tr('Böschung entfernen', 'Remove slope')


def outputs(src):
    project = QgsProject.instance()
    for key, extra in [('rd/schraffen', 'nr'), (LINK, 'deckkraft')]:
        ref = str(src.customProperty(key, ''))
        if not ref:
            continue
        layer = project.mapLayer(ref)
        valid = (isinstance(layer, QgsVectorLayer) and layer != src and layer.isValid()
                 and layer.geometryType() == Qgis.GeometryType.Polygon
                 and {'ok_id','uk_id','paar',extra} <= set(layer.fields().names()))
        yield layer if valid else None


def plan(canvas, point):
    hits = set()
    project = QgsProject.instance()
    visible = {layer.id() for layer in canvas.layers()}
    for src in project.mapLayers().values():
        for layer in outputs(src):
            if layer is None or layer.id() not in visible:
                continue
            xy = canvas.mapSettings().mapToLayerCoordinates(layer, point)
            pt = QgsGeometry.fromPointXY(xy)
            req = QgsFeatureRequest().setFilterRect(pt.boundingBox().buffered(1e-7))
            for row in layer.getFeatures(req):
                if row.geometry().intersects(pt):
                    hits.add((src.id(), str(row['paar'])))
    if not hits:
        raise ValueError(tr('Bitte direkt auf eine verknüpfte Fläche oder Schraffe klicken.',
                            'Click directly on a linked area or hachure.'))
    if len(hits) != 1:
        raise ValueError(tr('Mehrere Böschungen getroffen. Bitte eindeutige Stelle wählen.',
                            'Multiple slopes hit. Click an unambiguous location.'))
    source, key = hits.pop()
    if not re.fullmatch('[a-fA-F0-9]{64}', key):
        raise ValueError(tr('Ungültige Paar-ID.', 'Invalid pair ID.'))
    tasks = []
    for layer in outputs(project.mapLayer(source)):
        if layer is None or layer.subsetString():
            raise ValueError(tr('Verknüpfter Layer fehlt oder ist gefiltert.', 'Linked layer missing or filtered.'))
        rows = list(layer.getFeatures(QgsFeatureRequest().setFilterExpression(
            '"paar" = ' + repr(key))))
        if not rows:
            continue
        if len({(f['ok_id'], f['uk_id']) for f in rows}) != 1 or ('nr' not in layer.fields().names() and len(rows)>1):
            raise ValueError(tr('Paar-ID nicht eindeutig.', 'Ambiguous pair ID.'))
        tasks.append((layer, {f.id() for f in rows}))
    if not tasks:
        raise ValueError(tr('Kein Treffer.', 'No match.'))
    return tasks


def remove(tasks):
    opened, commands = [], []
    try:
        for layer, ids in tasks:
            if not layer.isEditable():
                if not layer.startEditing():
                    raise ValueError(tr('Layer nicht bearbeitbar.','Cannot edit layer.'))
                opened.append(layer)
            if layer.isEditCommandActive():
                raise ValueError(tr('Laufende Bearbeitung abschließen.', 'Finish current edit command.'))
            layer.beginEditCommand(TITLE)
            commands.append(layer)
        for layer, ids in tasks:
            if not layer.deleteFeatures(list(ids)):
                raise ValueError(tr('Löschen fehlgeschlagen.', 'Deletion failed.'))
    except Exception:
        for layer in reversed(commands):
            layer.destroyEditCommand()
        for layer in reversed(opened):
            layer.rollBack()
        raise
    for layer in commands:
        layer.endEditCommand()
        layer.triggerRepaint()


class RemoveTool(QgsMapTool):
    def __init__(self, iface):
        super().__init__(iface.mapCanvas())
        self.iface = iface
        self.setCursor(Qt.CursorShape.CrossCursor)

    def canvasReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.iface.actionPan().trigger()
        elif event.button() == Qt.MouseButton.LeftButton:
            self.pick(event.mapPoint())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.iface.actionPan().trigger()
        else:
            super().keyPressEvent(event)

    def pick(self, point):
        bar = self.iface.messageBar()
        try:
            tasks = plan(self.canvas(), point)
            counts = '\n'.join(f'{layer.name()} ({len(ids)})' for layer, ids in tasks)
            question = tr('Diese Objekte entfernen? OK und UK bleiben erhalten.',
                          'Remove these features? Crest and toe will be retained.')
            buttons = QMessageBox.StandardButton
            if QMessageBox.question(self.iface.mainWindow(), TITLE, question+'\n'+counts,
                                    buttons.Yes | buttons.No, buttons.No) != buttons.Yes:
                return
            if plan(self.canvas(), point) != tasks:
                raise ValueError(tr('Ausgabe geändert. Bitte erneut klicken.', 'Output changed. Click again.'))
            remove(tasks)
            bar.pushInfo(TITLE, tr('Änderungen je Layer speichern oder rückgängig machen.',
                                   'Save or undo edits separately in each layer.'))
        except Exception as exc:
            bar.pushWarning(TITLE, str(exc))
