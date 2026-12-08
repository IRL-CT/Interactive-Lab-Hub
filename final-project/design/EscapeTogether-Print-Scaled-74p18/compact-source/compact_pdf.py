from pathlib import Path
import copy,json,hashlib
from pypdf import PdfReader,PdfWriter,PageObject,Transformation
from pypdf.generic import RectangleObject,DictionaryObject,NameObject,NumberObject
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import letter
R=Path(__file__).resolve().parent.parent;src=R/'实物缩放74.18pct-Letter整面贴膜.pdf';dest=R/'实物缩放74.18pct-Letter整面贴膜-紧凑3页.pdf'
hash_before=hashlib.sha256(src.read_bytes()).hexdigest();reader=PdfReader(src)
manifest=json.loads((R/'source/print_manifest.json').read_text());panels={name:(page-1,x,y,w,h) for page,name,x,y,w,h in manifest['face_panels']}
fronts=[panels[x] for x in ['front','deck','speaker_face']]
x=min(p[1] for p in fronts);y=min(p[2] for p in fronts);w=fronts[0][3];h=sum(p[4] for p in fronts)
items={'front_shell':(0,x,y,w,h),'left':panels['left'],'right':panels['right'],'back':panels['back'],'top':panels['top'],'bottom':panels['bottom']}
# Coordinates are mm from the Letter page's top-left. Only translations and
# one exact 90-degree rotation; the already-approved artwork is not rescaled.
bh=items['back'][4];sh=items['left'][4]
layout=[ [('front_shell',12,18,False),('top',153,18,True)], [('left',12,18,False),('right',12,18+sh+5,False)], [('back',12,18,False),('bottom',12,18+bh+5,False)] ]
notes=['前壳整片 + 顶板（顶板旋转90°，剪下后转正）','左右侧面；沿外轮廓剪下','后板 + 底面']
pdfmetrics.registerFont(TTFont('CN','/System/Library/Fonts/Supplemental/Arial Unicode.ttf'))
headers=R/'compact-source/page_labels.pdf';c=canvas.Canvas(str(headers),pagesize=letter)
for n,note in enumerate(notes,1):
 c.setFillColorRGB(.08,.29,.24);c.setFont('CN',9);c.drawString(12*mm,letter[1]-9*mm,f'紧凑排版 {n}/3 · {note}')
 c.setFont('CN',7);c.drawString(12*mm,letter[1]-14*mm,'原贴膜尺寸不变；Letter / Actual Size 100%，请勿再缩放。')
 # Vertical 50mm scale in unused right column; it is actual size.
 c.setLineWidth(.35);xx=205*mm;y1=letter[1]-208*mm;y2=letter[1]-258*mm;c.line(xx,y1,xx,y2)
 for yy in [y1,y2]:c.line(xx-1.2*mm,yy,xx+1.2*mm,yy)
 c.saveState();c.translate(202*mm,(y1+y2)/2);c.rotate(90);c.setFont('CN',6);c.drawCentredString(0,0,'50 mm');c.restoreState();c.showPage()
c.save();labelreader=PdfReader(headers);writer=PdfWriter();records=[]
for n,placed in enumerate(layout):
 page=PageObject.create_blank_page(width=letter[0],height=letter[1]);boxes=[]
 for name,dx,ytop,rotate in placed:
  idx,x,y,w,h=items[name];tw,th=(h,w) if rotate else(w,h)
  assert dx>=10 and ytop>=18 and dx+tw<=205.9 and ytop+th<=269.4,(name,dx,ytop,tw,th)
  for xx,yy,ww,hh in boxes:assert dx+tw<=xx or xx+ww<=dx or ytop+th<=yy or yy+hh<=ytop
  boxes.append((dx,ytop,tw,th));part=copy.deepcopy(reader.pages[idx])
  sx=x*mm;sy=letter[1]-(y+h)*mm
  crop=RectangleObject((sx,sy,(x+w)*mm,letter[1]-y*mm));part.cropbox=crop;part.trimbox=crop
  tx=dx*mm;ty=letter[1]-(ytop+th)*mm
  matrix=(0,1,-1,0,tx+h*mm+sy,ty-sx) if rotate else (1,0,0,1,tx-sx,ty-sy)
  # Both linear transforms have unit scale and determinant +1.
  a,b,cc,d,e,f=matrix;assert a*a+b*b==1 and cc*cc+d*d==1 and a*cc+b*d==0 and a*d-b*cc==1
  page.merge_transformed_page(part,Transformation(matrix),expand=False)
  records.append(dict(name=name,source_page=idx+1,source_size_mm=[w,h],destination_page=n+1,destination_bbox_mm=[dx,ytop,tw,th],rotation_degrees=90 if rotate else 0,additional_scale=1))
 page.merge_page(labelreader.pages[n]);page[NameObject('/UserUnit')]=NumberObject(1);page[NameObject('/Rotate')]=NumberObject(0);writer.add_page(page)
writer._root_object[NameObject('/ViewerPreferences')]=DictionaryObject({NameObject('/PrintScaling'):NameObject('/None')})
writer.add_metadata({'/Title':'Compact 3-page Letter layout - Original film dimensions unchanged','/Subject':'Reposition only; artwork scale unchanged; top panel rotated 90 degrees'})
with dest.open('wb') as out:writer.write(out)
assert hash_before==hashlib.sha256(src.read_bytes()).hexdigest()
assert len(records)==6 and len(PdfReader(dest).pages)==3
(R/'compact-source/layout_verification.json').write_text(json.dumps(dict(source_pdf=str(src),source_sha256=hash_before,pages_before=6,pages_after=3,placements=records),ensure_ascii=False,indent=2))
print('PASS: 6 original pieces repacked from 6 to 3 Letter pages; additional scale=1 for every piece; top panel rotated 90 degrees; source PDF unchanged.')
