# SPDX-License-Identifier: GPL-3.0
from qgis.core import (Qgis, QgsFeature, QgsFillSymbol, QgsProject, QgsProperty,
                       QgsSymbolLayer, QgsVectorLayer)
from qgis.gui import QgsColorButton
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                                 QSpinBox)
from . import tr

TABLE = 'Top_Boeschungsflaechen'
LINK = 'rd/boeschungsflaechen'


def make_layer(src, zones, style):
    uri = ('Polygon?field=ok_id:long&field=uk_id:long&field=paar:string(64)'
           '&field=farbe:string(7)&field=deckkraft:integer&field=rand:string(8)')
    out = QgsVectorLayer(uri, tr('Böschungsflächen', 'Slope areas'), 'memory')
    out.setCrs(src.crs())
    rows = []
    for ok, uk, pair, geom in zones:
        if geom.isMultipart():
            if len(geom.asGeometryCollection()) != 1:
                raise ValueError(tr('Getrennte Teilflächen.', 'Disconnected areas.'))
            geom = geom.asGeometryCollection()[0]
        row = QgsFeature(out.fields())
        row.setGeometry(geom)
        row.setAttributes([ok, uk, pair, *style])
        rows.append(row)
    if not out.dataProvider().addFeatures(rows)[0]:
        raise ValueError(tr('Flächen nicht gespeichert.', 'Failed to store areas.'))
    out.updateExtents()
    symbol = QgsFillSymbol.createSimple({'color': '175,145,100,0',
                                         'outline_color': '76,63,46',
                                         'outline_width': '0.18'})
    props = QgsSymbolLayer.Property
    for key, expr in [(props.FillColor, """CASE WHEN coalesce(trim("farbe"), '') = '' OR coalesce("deckkraft", 0) <= 0 THEN color_rgba(0,0,0,0) ELSE set_color_part(trim("farbe"),'alpha',round(255.0 * clamp(0,"deckkraft",100) / 100)) END"""),
                      (props.StrokeStyle, '"rand"')]:
        symbol.symbolLayer(0).setDataDefinedProperty(key, QgsProperty.fromExpression(expr))
    out.renderer().setSymbol(symbol)
    return out


def register_area(src, out, above):
    project = QgsProject.instance()
    root = project.layerTreeRoot()
    node = root.findLayer(above.id()) if above else None
    project.addMapLayer(out, False)
    if node:
        group = node.parent()
        group.insertLayer(group.children().index(node) + 1, out)
    else:
        root.insertLayer(0, out)
    if root.hasCustomLayerOrder():
        order = [x for x in root.customLayerOrder() if x != out]
        order.insert(order.index(above) + 1 if above in order else 0, out)
        root.setCustomLayerOrder(order)
    src.setCustomProperty(LINK, out.id())
    project.setDirty(True)


class Settings(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr('Böschungsflächen', 'Slope areas'))
        form = QFormLayout(self)
        self.color = QgsColorButton(self)
        self.color.setColor(QColor('#b39971'))
        self.opacity = QSpinBox()
        self.opacity.setRange(0, 100)
        self.opacity.setSuffix(' %')
        self.opacity.setValue(35)
        self.outline = QComboBox()
        self.outline.addItems([tr('Keine', 'None'), tr('Durchgezogen', 'Solid'),
                               tr('Gestrichelt', 'Dashed')])
        form.addRow(tr('Füllfarbe', 'Fill colour'), self.color)
        form.addRow(tr('Deckkraft', 'Opacity'), self.opacity)
        form.addRow(tr('Umrandung', 'Outline'), self.outline)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def style(self):
        return (self.color.color().name(), self.opacity.value(),
                ('no', 'solid', 'dash')[self.outline.currentIndex()])

    def configure(self):
        color, opacity, outline = self.style()
        if not self.exec():
            self.color.setColor(QColor(color))
            self.opacity.setValue(opacity)
            self.outline.setCurrentIndex(('no', 'solid', 'dash').index(outline))


def linked_pairs(src, hatches, errors=None):
    """Use complete source edges, even when only a short hachure is selected."""
    from . import field
    rows = hatches.getSelectedFeatures() if hatches.selectedFeatureCount() else hatches.getFeatures()
    keys = {(int(r['ok_id']), int(r['uk_id']), str(r['paar'])) for r in rows}
    if not keys:
        raise ValueError(tr('Keine Schraffen vorhanden.', 'No hachures found.'))
    name = field(src)
    for ok, uk, signature in sorted(keys):
        a, b = src.getFeature(ok), src.getFeature(uk)
        if not (a.isValid() and b.isValid() and str(a[name]).strip().lower() == 'ok'
                and str(b[name]).strip().lower() == 'uk'):
            if errors is not None:
                errors[ok] = errors[uk] = tr('OK/UK fehlt oder Typ falsch.', 'Missing or misclassified edge.')
                continue
            raise ValueError(tr('OK/UK nicht gefunden. Bitte den Kantenlayer wählen.',
                                'Missing crest/toe. Choose the edge layer.'))
        yield a, b, signature
