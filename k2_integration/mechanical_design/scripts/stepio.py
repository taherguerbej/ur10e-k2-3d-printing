"""STEP and GLB export of assemblies, and a STEP reader that reports names, colours, transforms and solids."""
import cadquery as cq
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application

SCHEMA = 'AP214IS'                  # read by every SOLIDWORKS and 3DEXPERIENCE release; 'AP242DIS' is also possible


def _settings(schema):
    STEPCAFControl_Writer()         # initialises the static parameters
    Interface_Static.SetCVal_s('write.step.schema', schema)
    Interface_Static.SetCVal_s('write.step.unit', 'MM')
    Interface_Static.SetIVal_s('write.precision.mode', 0)
    Interface_Static.SetCVal_s('write.step.product.name', 'K2 UR10e conceptual')


def to_document(asm):
    """XCAF document with one named, coloured label per part and one named label per sub-assembly. cadquery's own
    converter leaves the sub-assemblies unnamed, and SOLIDWORKS then shows numbers in the feature tree."""
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString('XmlOcaf'))
    app.InitDocument(doc)
    st, ct = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    st.SetAutoNaming_s(False)
    name = lambda label, n: TDataStd_Name.Set_s(label, TCollection_ExtendedString(n))          # noqa: E731

    def go(a):
        if a.obj is not None and not a.children:
            sh = a.obj.val() if isinstance(a.obj, cq.Workplane) else a.obj
            w = sh.wrapped
            if not w.Location().IsIdentity():                     # a located shape would become an extra assembly level
                w = BRepBuilderAPI_Transform(w.Located(TopLoc_Location()), w.Location().Transformation(), True).Shape()
            lab = st.AddShape(w, False)
            if a.color:
                ct.SetColor(lab, a.color.wrapped, XCAFDoc_ColorType.XCAFDoc_ColorGen)
        else:
            lab = st.NewShape()
            for c in a.children:
                name(st.AddComponent(lab, go(c), c.loc.wrapped), c.name.split('/')[-1])
        name(lab, a.name.split('/')[-1])
        return lab
    go(asm)
    st.UpdateAssemblies()
    return doc


def _write(doc, path, schema):
    _settings(schema)
    w = STEPCAFControl_Writer()
    w.SetColorMode(True); w.SetNameMode(True); w.SetLayerMode(True)
    w.Transfer(doc, STEPControl_AsIs)
    if w.Write(path) != IFSelect_RetDone:
        raise RuntimeError('STEP write failed: ' + path)


def write_assembly(asm, path, schema=SCHEMA):
    _write(to_document(asm), path, schema)


def write_part(shape, name, color, path, schema=SCHEMA):
    """A single named and coloured component."""
    _write(to_document(cq.Assembly(shape, name=name, color=cq.Color(*color))), path, schema)


def _name(label):
    n = TDataStd_Name()
    return n.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), n) else ''


def read_assembly(path):
    """[(path of names, placed cq.Shape, rgb or None)] for every leaf, plus the free-shape names."""
    doc = TDocStd_Document(TCollection_ExtendedString('XmlOcaf'))
    r = STEPCAFControl_Reader()
    r.SetColorMode(True); r.SetNameMode(True)
    if r.ReadFile(path) != IFSelect_RetDone:
        raise RuntimeError('STEP read failed: ' + path)
    r.Transfer(doc)
    st, ct = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    out = []

    def color(shape):
        c = Quantity_Color()
        for s in [shape] + [x.wrapped for x in cq.Shape.cast(shape).Solids()] + [x.wrapped for x in cq.Shape.cast(shape).Faces()[:1]]:
            for t in (XCAFDoc_ColorType.XCAFDoc_ColorGen, XCAFDoc_ColorType.XCAFDoc_ColorSurf):
                if ct.GetColor(s, t, c):
                    return (c.Red(), c.Green(), c.Blue())
        return None

    def go(label, loc, names):
        ref = TDF_Label()
        target = label
        nm = _name(label)
        if XCAFDoc_ShapeTool.IsReference_s(label):
            loc = loc.Multiplied(XCAFDoc_ShapeTool.GetLocation_s(label))
            XCAFDoc_ShapeTool.GetReferredShape_s(label, ref)
            target = ref
            nm = nm or _name(ref)
            if nm.startswith('NAUO') or nm.startswith('=>'):
                nm = _name(ref)
        if XCAFDoc_ShapeTool.IsAssembly_s(target):
            seq = TDF_LabelSequence()
            XCAFDoc_ShapeTool.GetComponents_s(target, seq)
            for i in range(1, seq.Length() + 1):
                go(seq.Value(i), loc, names + [nm])
        else:
            s = XCAFDoc_ShapeTool.GetShape_s(target)
            out.append(('/'.join(names + [nm]), cq.Shape.cast(s.Moved(loc)), color(s)))
    free = TDF_LabelSequence()
    st.GetFreeShapes(free)
    for i in range(1, free.Length() + 1):
        go(free.Value(i), TopLoc_Location(), [])
    return out


def schema_of(path):
    with open(path, errors='replace') as f:
        for line in f:
            if 'FILE_SCHEMA' in line:
                return line.strip()
    return ''
