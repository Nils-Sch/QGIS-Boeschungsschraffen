from qgis.core import (QgsGeometry as G, QgsPointXY as P, QgsVectorLayer, QgsFeature,
    QgsProject, QgsUnitTypes, QgsFillSymbol, QgsVectorFileWriter)
from math import ceil, hypot
import bisect, os, random

def line(a):
    return G.fromPolylineXY(a)

def ring(a):
    return G.fromPolygonXY([a+[a[0]]])

def prepare(a,b,tol,mode=0):
    gaps=[p[0].distance(p[-1]) for p in (a,b)]
    closed=[d<=min(tol,line(p).length()/10) for d,p in zip(gaps,(a,b))]
    if mode==1:
        closed=[False,False]
    elif mode==2:
        if max(gaps)>tol:
            raise ValueError(f'Ringlücken OK {gaps[0]:.3f} m, UK {gaps[1]:.3f} m. Toleranz {tol:.2f} m.')
        closed=[True,True]
    elif not all(closed):
        closed=[False,False]
    if not all(closed) and min(gaps)<1e-8:
        raise ValueError(f'Offene Linien erwartet. Lücken OK {gaps[0]:.3f} m, UK {gaps[1]:.3f} m. Ringschluss prüfen.')
    if all(closed):
        a,b=[p[:-1] if p[0]==p[-1] else p for p in (a,b)]
        def sign(p):
            return sum((q.x()-r.x())*(q.y()+r.y()) for q,r in zip(p,p[1:]+p[:1]))
        if sign(a)*sign(b)<0: b=b[::-1]
        x,y=ring(a),ring(b)
        if not (x.contains(y) or y.contains(x)): raise ValueError('Ringe nicht ineinander.')
        zone=x.symDifference(y)
        # Start on a straight stretch to avoid a seam in the fan.
        i=max(range(len(a)),key=lambda i:a[i-1].distance(a[i]))
        p=P(a[i-1]+(a[i]-a[i-1])*0.5)
        a=[p]+a[i:]+a[:i]+[p]
        _,q,k,_=line(b+[b[0]]).closestSegmentWithContext(p)
        b=[q]+b[k:]+b[:k]+[q]
    else:
        if a[0].distance(b[0])+a[-1].distance(b[-1])>a[0].distance(b[-1])+a[-1].distance(b[0]):
            b=b[::-1]
        zone=ring(a+b[::-1])
    if not zone.isGeosValid() or zone.area()<=0 or line(a).crosses(line(b)):
        raise ValueError('Ungültiger Streifen. Kanten und Enden prüfen.')
    return line(a),line(b),zone,all(closed)

def match(a,b,step):
    # Monotone alignment of the two arc lengths by minimum accumulated distance.
    n,m=[max(4,ceil(c.length()/step)) for c in (a,b)]
    if n*m>3500000: raise ValueError('Bitte kürzere Abschnitte wählen.')
    da,db=a.length()/n,b.length()/m
    def samples(g,h,k):
        return [g.interpolate(min(g.length(),i*h)).asPoint() for i in range(k+1)]
    A,B=samples(a,da,n),samples(b,db,m)
    prev=[float('inf')]*(m+2)
    back=[]
    for i,p in enumerate(A):
        row=[float('inf')]*(m+2)
        moves=bytearray(m+1)
        for j,q in enumerate(B):
            cost=p.sqrDist(q)
            v=prev[j-1]+2*cost
            u=min(prev[j],row[j-1])+cost+step**2
            if u<v:
                v=u
                moves[j]=1 if prev[j]<row[j-1] else 2
            row[j]=v if i+j else 0
        prev=row
        back.append(moves)
    i,j=n,m
    path=[]
    while i+j:
        path.append(((i*da+j*db)/2,i*da))
        move=back[i][j]
        i-=move!=2
        j-=move!=1
    path.append((0.,0.))
    return list(zip(*reversed(path)))

def generate(a,b,spacing,short,width,tol,variation,bottom=.17,jitter=0,mode=0):
    a,b,zone,loop=prepare(a,b,tol,mode)
    u,v=match(a,b,max(0.5,spacing/3))
    total=u[-1]
    count=max(2,2*round(total/spacing/2))
    pitch=total/count
    def station(t):
        if t<0:return -station(-t)
        if t>total:return 2*v[-1]-station(2*total-t)
        k=max(1,bisect.bisect_left(u,t))
        return v[k-1]+(v[k]-v[k-1])*(t-u[k-1])/(u[k]-u[k-1])
    rng=random.Random(1860)
    feet=random.Random(1877)
    used=[]
    for i in range(count):
        t=pitch*(i+0.5+rng.uniform(-variation,variation))
        s=sum(station(t+j*min(pitch,total/10)*0.45) for j in range(-4,5))/9
        s=0.93*s+0.07*t*a.length()/total
        p=a.interpolate(s).asPoint()
        q=b.interpolate(2*t-s).asPoint()
        size=p.distance(q)
        if size<0.05:continue
        fraction=short*rng.uniform(1-variation,1+variation) if i%2 else 1
        end=P(p+(q-p)*min(1,fraction))
        dx,dy=(q.x()-p.x())/size,(q.y()-p.y())/size
        ds=(station(t+pitch*.45)-station(t-pitch*.45))/.9
        w=min(width*.5*rng.uniform(1-variation,1+variation),max(.16,ds*.35))
        def side(pt,r):return P(pt.x()-dy*r,pt.y()+dx*r)
        foot=bottom*.5*feet.uniform(1-jitter,1+jitter)
        tips=[side(end,foot),side(end,-foot)] if foot>0 else [end]
        geom=ring([side(p,w),*tips,side(p,-w)]).intersection(zone)
        if geom.isEmpty() or geom.area()<0.001:continue
        if geom.isMultipart():geom=max(geom.asGeometryCollection(),key=lambda g:g.area())
        if geom.distance(G.fromPointXY(p))>0.001:continue
        if any(geom.boundingBox().intersects(g.boundingBox()) and geom.intersects(g) for g in used):continue
        used.append(geom)
        yield geom,i,size

def field(layer):
    return next((n for n in ('typ','klasse') if layer.fields().indexOf(n)>=0),None)

def edges(layer,all_pairs=False):
    from qgis.core import QgsFeatureRequest
    name=field(layer)
    def kind(f):return str(f[name]).strip().lower()
    def available():
        req=QgsFeatureRequest().setFilterExpression(f'''lower(trim("{name}")) IN ('ok','uk')''')
        return list(layer.getFeatures(req))
    picked=not all_pairs and layer.selectedFeatureCount()>0
    fs=list(layer.getSelectedFeatures()) if picked else available()
    fs=[f for f in fs if kind(f) in ('ok','uk')]
    if len(fs)==1 and layer.geometryType()==2 and picked:
        a=fs[0]
        g=a.geometry()
        matches=[f for f in available() if kind(f)!=kind(a) and
                 (g.contains(f.geometry()) or f.geometry().contains(g))]
        if len(matches)==1:fs.extend(matches)
        else:raise ValueError('Kein eindeutiges Gegenstück. Bitte OK und UK gemeinsam auswählen.')
    return fs

def build(layer,spacing=2.5,short=.52,width=.76,tol=1.1,variation=.08,bottom=.17,jitter=0,mode=0,all_pairs=False):
    if layer.crs().mapUnits()!=QgsUnitTypes.DistanceMeters or not field(layer):
        raise ValueError('Meter-KBS und Feld typ oder klasse (ok/uk) erforderlich.')
    fs=edges(layer,all_pairs)
    def points(f):
        g=f.geometry()
        if g.isEmpty():raise ValueError('Leere Kante.')
        if g.isMultipart():
            parts=g.asGeometryCollection()
            if len(parts)!=1:raise ValueError('Bitte je Kante nur einen zusammenhängenden Teil wählen.')
            g=parts[0]
        if g.type()==2:
            rings=g.asPolygon()
            if len(rings)!=1:raise ValueError('Bitte OK und UK als separate Polygone ohne Löcher wählen.')
            pts=rings[0]
        else:pts=g.asPolyline()
        if len(pts)<2 or not line(pts).isSimple():raise ValueError('Kanten auf Selbstschnitt prüfen.')
        return pts
    ok,uk=[[f for f in fs if str(f[field(layer)]).strip().lower()==t] for t in ('ok','uk')]
    if not ok or len(ok)!=len(uk) or len(fs)!=2*len(ok):
        raise ValueError('Gleich viele OK und UK auswählen, bei Bedarf nur ein Paar.')
    dest=QgsVectorLayer('Polygon?field=ok_id:long&field=uk_id:long&field=nr:integer&field=art:string&field=breite_m:double&field=paar:string(64)','Böschungsschraffen','memory')
    dest.setCrs(layer.crs())
    records=[]
    for f in ok:
        a=points(f)
        h=min(uk,key=lambda x:line(a).hausdorffDistance(line(points(x))))
        uk.remove(h)
        before=len(records)
        import hashlib
        pair=hashlib.sha256(bytes(f.geometry().asWkb())+bytes(h.geometry().asWkb())).hexdigest()
        for geom,i,size in generate(a,points(h),spacing,short,width,tol,variation,bottom,jitter,mode):
            rec=QgsFeature(dest.fields())
            rec.setAttributes([f.id(),h.id(),i+1,'kurz' if i%2 else 'lang',size,pair])
            rec.setGeometry(geom)
            records.append(rec)
        if len(records)==before:raise ValueError('Keine passenden Schraffen.')
    if not dest.dataProvider().addFeatures(records)[0]:raise ValueError('Schreibfehler')
    dest.updateExtents()
    dest.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'55,46,36,245','outline_style':'no'}))
    return dest

def save(layer,path):
    if os.path.exists(path): raise ValueError('Bitte neuen Dateinamen wählen.')
    opt=QgsVectorFileWriter.SaveVectorOptions()
    opt.driverName='GPKG'
    opt.layerName='Schraffen'
    result=QgsVectorFileWriter.writeAsVectorFormatV3(layer,path,QgsProject.instance().transformContext(),opt)
    if result[0]:raise ValueError(str(result))
    out=QgsVectorLayer(path+'|layername=Schraffen','Böschungsschraffen','ogr')
    if not out.isValid() or out.featureCount()!=layer.featureCount():raise ValueError('Ausgabe unvollständig.')
    out.setRenderer(layer.renderer().clone())
    out.saveStyleToDatabase('Historisch','Schraffen',True,'')
    return out

def merge(target,batch):
    if target.crs()!=batch.crs() or not set(batch.fields().names()).issubset(target.fields().names()):
        raise ValueError('Ziel passt nicht zum Kantenlayer.')
    features=list(batch.getFeatures())
    def ids(f):return (f['ok_id'],f['uk_id'])
    pairs={ids(f) for f in features}
    keys={f['paar'] for f in features}
    remove=[f.id() for f in target.getFeatures() if f['paar'] in keys or ids(f) in pairs]
    rows=[]
    for f in features:
        row=QgsFeature(target.fields())
        for name in batch.fields().names():row[name]=f[name]
        row.setGeometry(f.geometry())
        rows.append(row)
    opened=not target.isEditable()
    if opened and not target.startEditing():raise ValueError('Ziel ist schreibgeschützt.')
    target.beginEditCommand('Böschungsschraffen aktualisieren')
    try:
        if remove and not target.deleteFeatures(remove):raise ValueError('Ersetzen fehlgeschlagen.')
        if not target.addFeatures(rows):raise ValueError('Einfügen fehlgeschlagen.')
    except Exception:
        target.destroyEditCommand()
        if opened:target.rollBack()
        raise
    target.endEditCommand()
    target.updateExtents()
    target.triggerRepaint()

def register(src,out):
    src.setCustomProperty('rd/schraffen',out.id())
    project=QgsProject.instance()
    project.addMapLayer(out)
    root=project.layerTreeRoot()
    if root.hasCustomLayerOrder():
        root.setCustomLayerOrder([out]+[l for l in root.customLayerOrder() if l!=out])
    project.setDirty(True)

_live = set()

class Plugin:
    def __init__(self,iface):
        self.iface=iface
    def initGui(self):
        from qgis.PyQt.QtWidgets import QAction
        from qgis.PyQt.QtGui import QIcon
        self.action=QAction(QIcon(os.path.join(os.path.dirname(__file__),'icon.svg')),'Böschungsschraffen',self.iface.mainWindow())
        if self.action.icon().isNull():
            from qgis.core import QgsApplication
            self.action.setIcon(QgsApplication.getThemeIcon('/mActionAddLine.svg'))
        self.action.setObjectName("RD_Schraffen")
        self.action.triggered.connect(self.launch)
        _live.add(self)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToVectorMenu('Böschungsschraffen',self.action)
    def launch(self,checked=False):
        try:
            self.run()
        except Exception as exc:
            from qgis.PyQt.QtWidgets import QMessageBox
            QMessageBox.warning(self.iface.mainWindow(),"Schraffen",str(exc))
    def unload(self):
        _live.discard(self)
        self.action.triggered.disconnect(self.launch)
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginVectorMenu('Böschungsschraffen',self.action)
    def run(self):
        from qgis.PyQt.QtWidgets import (QDialog,QFormLayout,QDoubleSpinBox,QLabel,
            QDialogButtonBox,QFileDialog,QMessageBox,QCheckBox)
        layer=self.iface.activeLayer()
        parent=self.iface.mainWindow()
        from qgis.PyQt.QtWidgets import QComboBox
        layers=[l for l in QgsProject.instance().mapLayers().values()
                if isinstance(l,QgsVectorLayer) and l.geometryType() in (1,2)
                and field(l)]
        if not layers:
            QMessageBox.information(parent,'Schraffen','Linien- oder Polygonlayer mit Feld typ oder klasse laden.')
            return
        layers.sort(key=lambda l:(l!=layer,l.name().lower() not in ('boeschung','top_flaechen') or not l.selectedFeatureCount(),l.name()))
        d=QDialog(parent)
        d.setWindowTitle('Böschungsschraffen')
        form=QFormLayout(d)
        source=QComboBox()
        for l in layers:
            n=l.selectedFeatureCount()
            source.addItem(l.name()+'  -  '+(str(n)+' ausgewählt' if n else 'alle OK/UK'))
        form.addRow('Kantenlayer',source)
        info=QLabel()
        form.addRow(info)
        def describe(idx):
            layer=layers[idx]
            try:
                fs=edges(layer)
                names=[str(f[field(layer)]).upper()+' '+str(f.id()) for f in fs]
                info.setText('Kanten aus '+field(layer)+'  ·  '+(', '.join(names) if len(names)<=4 and names else str(len(names))+' Kanten'))
            except ValueError as ex:info.setText(str(ex))
        describe(0)
        source.currentIndexChanged.connect(describe)
        mode=QComboBox()
        mode.addItems(['Automatisch je Paar','Offene Linien','Geschlossene Ringe'])
        form.addRow('Kantenform',mode)
        boxes=[]
        for title,low,high,x in [('Abstand (m)',.1,100,2.5),('Kurze Schraffe (%)',10,100,52),('Breite an OK (m)',.02,10,.76),('Breite unten (m)',0,10,.17),('Zufall unten (± %)',0,100,0),('Ringschluss bis (m)',0,10,1.10),('Variation oben und Abstand (%)',0,20,8)]:
            box=QDoubleSpinBox()
            box.setRange(low,high)
            box.setSingleStep(.01 if high<=10 else 1)
            box.setValue(x)
            boxes.append(box)
            form.addRow(title,box)
        mode.currentIndexChanged.connect(lambda i:boxes[5].setEnabled(i!=1))
        project=QgsProject.instance()
        from qgis.PyQt.QtWidgets import QCheckBox
        addonly=QCheckBox('Nur ergänzen · vorhandene Paare beibehalten')
        addonly.setChecked(True)
        target=QComboBox()
        def refresh(idx):
            target.clear()
            existing=project.mapLayer(str(layers[idx].customProperty('rd/schraffen','')))
            if existing:target.addItem(existing.name()+' · aktualisieren',existing.id())
            target.addItem('Neues GeoPackage …','file')
            target.addItem('Neuer temporärer Layer','memory')
            if not existing:target.setCurrentIndex(1)
            addonly.setEnabled(bool(existing))
        source.currentIndexChanged.connect(refresh)
        refresh(0)
        form.addRow('Ausgabe',target)
        form.addRow(addonly)
        form.addRow(QLabel('Aktualisieren ersetzt die bearbeiteten Paare. Andere bleiben erhalten.'))
        btn=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        btn.accepted.connect(d.accept)
        btn.rejected.connect(d.reject)
        form.addRow(btn)
        while d.exec_():
            layer=layers[source.currentIndex()]
            a,b,c,foot,jitter,e,h=[box.value() for box in boxes]
            try:
                out=build(layer,a,b/100,c,e,h/100,foot,jitter/100,mode.currentIndex())
                choice=target.currentData()
                count=out.featureCount()
                if choice in ('file','memory'):
                    if choice=='file':
                        path=QFileDialog.getSaveFileName(parent,'Neues GeoPackage',project.homePath(),'GeoPackage (*.gpkg)')[0]
                        if not path:continue
                        out=save(out,path if path.lower().endswith('.gpkg') else path+'.gpkg')
                    register(layer,out)
                    msg=f'{count} Schraffen erzeugt.'
                else:
                    dest=project.mapLayer(choice)
                    if addonly.isChecked():
                        existing=list(dest.getFeatures())
                        ids={(r['ok_id'],r['uk_id']) for r in existing}
                        hashes={r['paar'] for r in existing}
                        omit=[r.id() for r in out.getFeatures() if (r['ok_id'],r['uk_id']) in ids or r['paar'] in hashes]
                        if omit and not out.dataProvider().deleteFeatures(omit):raise ValueError('Filterfehler')
                        count=out.featureCount()
                        if not count:
                            self.iface.messageBar().pushInfo('Schraffen','Bereits vorhanden. Keine Änderung.')
                            break
                    merge(dest,out)
                    msg=f'{count} Schraffen aktualisiert. Layeränderungen in {dest.name()} speichern.'
                self.iface.setActiveLayer(layer)
                self.iface.messageBar().pushInfo('Schraffen',msg)
                break
            except Exception as exc:
                QMessageBox.warning(d,'Schraffen',str(exc))

def classFactory(iface):
    return Plugin(iface)
