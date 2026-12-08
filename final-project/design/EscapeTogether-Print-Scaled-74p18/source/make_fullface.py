from pathlib import Path
import json,math
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
R=Path(__file__).resolve().parent.parent
SCALE=135/182
OFFSET_X=215.9*(1-SCALE)/2
OFFSET_Y=279.4*(1-SCALE)/2
# Read dimensions, contours, apertures and fold lines from actual CUT SVGs.
import xml.etree.ElementTree as ET,re
SVG_ROOT=R.parent/'EscapeTogether-Phone-Enclosure-v8-mini/cutting/parts'
N={'s':'http://www.w3.org/2000/svg'}
P=[]
for f in sorted(SVG_ROOT.glob('*.svg')):
 root=ET.parse(f).getroot();w=float(root.attrib['width'].removesuffix('mm'));h=float(root.attrib['height'].removesuffix('mm'))
 cut=root.find("s:g[@id='CUT']",N);o=cut.find('s:polygon',N)
 pts=[tuple(map(float,p.split(','))) for p in o.attrib['points'].split()]
 holes=[]
 for e in cut:
  tag=e.tag.split('}')[-1]
  if tag=='circle':holes.append(['c',float(e.attrib['cx']),float(e.attrib['cy']),float(e.attrib['r'])])
  elif tag=='rect':holes.append(['r',*[float(e.attrib[k]) for k in ['x','y','width','height']]])
 score=root.find("s:g[@id='FOLD_GUIDE_DO_NOT_CUT']",N);folds=[]
 for e in score:folds.append(float(re.search(r'M0 ([0-9.]+)H',e.attrib['d']).group(1)))
 P.append(dict(name=f.stem,w=w,h=h,outline=pts,holes=holes,score=folds,svg=str(f)))
f1,f2=P[3]['score'];L=P[3]['h'];frontH=f1;deckH=f2-f1;speakerH=L-f2
assert P[0]['w']==P[3]['w']==P[4]['w']==P[5]['w']==182
assert P[1]['w']==P[2]['w']==180 and P[1]['h']==P[2]['h']==155
pdfmetrics.registerFont(TTFont('CN','/System/Library/Fonts/Supplemental/Arial Unicode.ttf'));pdfmetrics.registerFont(TTFont('Bold','/System/Library/Fonts/Supplemental/Arial Bold.ttf'));pdfmetrics.registerFont(TTFont('Round','/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf'))
C={'green':'#185545','mint':'#AECBAF','coral':'#EE796C','yellow':'#F4BE4F','lav':'#C4A4D4','cream':'#FBF0D8','dark':'#174A3D','line':'#B3B5A9'}
c=canvas.Canvas(str(R/'实物缩放74.18pct-Letter整面贴膜.pdf'),pagesize=letter);c.setTitle('Uniform Scale 135/182 - Full Face Film - Letter Print at 100%');page=0;bounds=[]
def col(s):return HexColor(C.get(s,s))
def text(*args,**kwargs):
 # This edition intentionally contains no visible text, including print labels.
 pass
def rect(x,y,w,h,fill,r=0):
 c.setFillColor(col(fill));c.setStrokeColor(col(fill))
 if r:c.roundRect(x,y,w,h,r,fill=1,stroke=0)
 else:c.rect(x,y,w,h,fill=1,stroke=0)
def ellipse(x,y,w,h,fill):c.setFillColor(col(fill));c.ellipse(x,y,x+w,y+h,fill=1,stroke=0)
def poly(points,fill):
 p=c.beginPath();p.moveTo(*points[0])
 for xy in points[1:]:p.lineTo(*xy)
 p.close();c.setFillColor(col(fill));c.drawPath(p,stroke=0,fill=1)
def guide(*args,**kwargs):
 # Actual cardboard apertures were adjusted by the user: omit old cut guides.
 pass
def outline(w,h):
 c.saveState();c.setLineWidth(.13);c.setStrokeColor(col('line'));c.rect(0,0,w,h,fill=0,stroke=1);c.restoreState()
def print_text(x,y,s,size=3):
 c.saveState();c.translate(x,y);c.scale(1,-1);c.setFillColor(col('dark'));c.setFont('CN',size);c.drawString(0,0,s);c.restoreState()
def start(n,subtitle):
 global page
 page=n;c.saveState();c.translate(0,letter[1]);c.scale(mm,-mm)
 print_text(12,12,f'按实物统一缩放 {SCALE*100:.4f}% / 第{n}页',4)
 dims={1:(P[3]['w'],P[3]['h']),2:(P[1]['w'],P[1]['h']),3:(P[2]['w'],P[2]['h']),4:(P[5]['w'],P[5]['h']),5:(P[4]['w'],P[4]['h']),6:(P[0]['w'],P[0]['h'])}
 w,h=dims[n];print_text(12,19,f'本页贴膜外框：{w*SCALE:.2f} × {h*SCALE:.2f} mm')
 print_text(12,25,'Letter / 100% Actual Size；文件已缩小，请勿再次设74.18%打印。',2.6)
 c.saveState();c.translate(OFFSET_X,OFFSET_Y);c.scale(SCALE,SCALE)
def finish():
 c.restoreState() # End artwork scale: the ruler must stay a real 100mm.
 c.setStrokeColor(col('dark'));c.setLineWidth(.18);c.line(12,273,112,273)
 for x in [12,62,112]:c.line(x,271.5,x,274.5)
 print_text(116,274,'100 mm',2.8)
 print_text(12,266,'实物约135×140mm；为保持等比，底膜135×133.52mm，深度留约6.48mm。',2.5)
 c.restoreState();c.showPage()
def face(name,x,y,w,h):
 assert 10<=x and x+w<=205.9 and y>=29 and y+h<=263,(name,x,y,w,h)
 for pp,nn,xx,yy,ww,hh in bounds:
  if pp==page:assert x+w<=xx or xx+ww<=x or y+h<=yy or yy+hh<=y,(name,nn)
 bounds.append((page,name,x,y,w,h));c.saveState();c.translate(x,y)
 clip=c.beginPath();clip.rect(0,0,w,h);c.clipPath(clip,fill=0,stroke=0)
def endface(w,h):outline(w,h);c.restoreState()
def phone(x,y,s,fill='yellow'):
 pts=[(.16,.04),(.36,0),(.46,.18),(.35,.3),(.28,.29),(.35,.49),(.5,.65),(.64,.72),(.66,.64),(.78,.55),(.96,.68),(1,.88),(.85,1),(.63,.96),(.38,.8),(.18,.58),(.04,.31),(0,.16)]
 poly([(x+a*s,y+b*s) for a,b in pts],fill)
def tree(x,y,w,h,fill):
 rect(x+w*.46,y+h*.72,w*.08,h*.28,fill);poly([(x+w*.5,y),(x+w*.82,y+h*.35),(x+w*.68,y+h*.35),(x+w,y+h*.78),(x,y+h*.78),(x+w*.31,y+h*.35),(x+w*.18,y+h*.35)],fill)
def cloud(x,y,w,h,fill):
 p=c.beginPath();p.moveTo(x,y+h);p.curveTo(x-1,y+h*.3,x+w*.14,y+h*.3,x+w*.23,y+h*.45);p.curveTo(x+w*.23,y-h*.05,x+w*.60,y-h*.1,x+w*.66,y+h*.4);p.curveTo(x+w*.9,y+h*.2,x+w,y+h*.5,x+w,y+h);p.close();c.setFillColor(col(fill));c.drawPath(p,fill=1,stroke=0)
def stripe(x,y,w,h,fill):poly([(x,y+1),(x+w,y),(x+w-2,y+h),(x,y+h-1)],fill)
# Page 1: each folded surface is an independent full-face piece.
start(1,'前立面 + 斜操作面 + 后仰扬声器面')
x=16.95;y=30
text(x,y-1.5,'A 前立面 / 收音面',2.4,fill='dark')
face('front',x,y,182,frontH);rect(0,0,182,frontH,'green')
rect(54,8,72,30,'lav',5);guide(59,12,62,22,2)
cloud(1,frontH-11,31,11,'mint');poly([(150,frontH),(162,frontH-14),(173,frontH),(182,frontH-8),(182,frontH)],'coral')
text(91,frontH-3,'ESCAPE TOGETHER',4,'Round','cream',True);endface(182,frontH);y+=frontH
text(x,y-1.5,'B 斜操作面 / 摇杆、扫描、通话按钮',2.4)
face('deck',x,y,182,deckH);rect(0,0,182,deckH,'green')
holes=P[3]['holes'];jh=next(h for h in holes if h[0]=='c' and h[-1]==16);scan=next(h for h in holes if h[0]=='r' and h[-2]==18.6);talk=next(h for h in holes if h[0]=='r' and h[-2]==15.6)
jx,jy=jh[1],jh[2]-f1;sx,sy=scan[1]+9.3,scan[2]+15.3-f1;tx,ty=talk[1]+7.8,talk[2]+6.3-f1
ellipse(jx-28,jy-28,56,56,'yellow')

rect(sx-18.3,sy-24.3,36.6,48.6,'yellow',2)
rect(tx-17.8,ty-16.3,35.6,32.6,'coral',2)
text(jx,jy+32,'MOVE',3.8,'Bold','cream',True);text(tx,ty-17,'TALK',3.5,'Bold','cream',True);text(sx,sy-24,'SCAN',3.5,'Bold','cream',True)
stripe(76,65,38,6,'lav');stripe(76,74,38,6,'yellow');stripe(76,83,38,6,'coral')
# Small corner accents are printed directly, no separate cutting.
poly([(0,0),(16,0),(0,11)],'mint');poly([(182,deckH),(166,deckH),(182,deckH-11)],'mint');endface(182,deckH);y+=deckH
text(x,y-1.5,'C 后仰面 / 扬声器',2.4)
face('speaker_face',x,y,182,speakerH);rect(0,0,182,speakerH,'green')
sp=[h for h in holes if h[0]=='c' and h[-1]==2];spmid=(min(h[2] for h in sp)+max(h[2] for h in sp))/2-f2
rect(6,spmid-24,170,48,'yellow',6);guide(12,spmid-18,158,36,2)
text(91,spmid+1,'SPEAKER',4.8,'Round','green',True)
# SPEAKER text lies inside the region to remove; outside frame has clean solid ink.
endface(182,speakerH);finish()
# Side pages: mirrored outlines, art is upright on both external faces.
for n,mirror in [(2,False),(3,True)]:
 start(n,('左侧整面' if not mirror else '右侧整面 / 外侧轮廓镜像'))
 fx,fy=17.95,45;face('right' if mirror else 'left',fx,fy,180,155)
 pts=[(180-a,b) if mirror else (a,b) for a,b in P[1]['outline']]
 poly(pts,'cream');clip=c.beginPath();clip.moveTo(*pts[0])
 for pt in pts[1:]:clip.lineTo(*pt)
 clip.close();c.saveState();c.clipPath(clip,fill=0,stroke=0)
 # Lower landscape spans the full side shape.
 cloud(-5,113,79,30,'mint');poly([(0,155),(40,117),(66,140),(106,99),(149,135),(180,112),(180,155)],'mint')
 poly([(30,155),(79,118),(126,155)],'green');poly([(68,126),(79,118),(91,127),(81,124),(76,127)],'cream')
 highx=18 if mirror else 123
 rect(highx,19,39,39,'green',4);phone(highx+8,25,25)
 stripe(highx-1,68,48,7,'lav');stripe(highx-1,79,48,7,'yellow');stripe(highx-1,90,48,7,'coral')
 tree(14 if not mirror else 140,112,22,37,'green');tree(40 if not mirror else 115,124,18,27,'green')
 # Logo on low base area remains inside the minimum 55mm-high part.
 text(90,148,'ESCAPE TOGETHER',4.8,'Round','cream',True)
 c.restoreState();c.setStrokeColor(col('line'));c.setLineWidth(.12);c.drawPath(clip,fill=0,stroke=1);c.restoreState()
 text(18,214,'按整个斜轮廓剪下贴侧面；该页不需要挖孔。',3)
 text(18,223,'前端低、后端高。左右两张为镜像，不用翻转打印。',3)
 finish()
# Page 4 back and camera shelf.
start(4,'可拆后板 + 摄像头水平顶面')
x=16.95;y=34;text(x,y-1.5,'D 后板 / 通风及走线面',2.4)
face('back',x,y,182,147);rect(0,0,182,147,'green')
text(91,25,'ESCAPE TOGETHER',6,'Round','cream',True);text(91,34,'PAPER COMMUNICATOR',2.8,'Bold','mint',True)
phone(20,12,24,'yellow');stripe(23,41,136,4,'lav')
# Broad vent clearance and cable clearance; crop only the film, never the cardboard.
rect(10,51,160,12,'mint',3);guide(13,53,154,8,1)
rect(50,90,122,47,'mint',4);guide(54,94,114,39,1);text(111,116,'CABLES',4.5,'Bold','green',True)
cloud(-1,129,45,18,'coral');text(12,80,'KEEP THE SIGNAL GOING',3.2,'Bold','cream');endface(182,147)
finish();start(5,'摄像头顶板');y=35;text(x,y-1.5,'E 顶面 / 摄像头用原底座放置',2.4)
face('top',x,y,182,60);rect(0,0,182,60,'cream');rect(41,5,100,50,'green',5)
stripe(5,7,28,6,'lav');stripe(5,17,28,6,'yellow');stripe(5,27,28,6,'coral');cloud(145,39,38,21,'mint');endface(182,60);finish()
# Page 5 optional bottom, without manufacturing holes or extra pieces.
start(6,'底面整张 / 可选，不需要可跳过此页')
x=16.95;y=41;face('bottom',x,y,182,180);rect(0,0,182,180,'cream')
for yy in [9,160]:stripe(9,yy,164,6,'mint')
rect(25,55,132,64,'green',8);phone(59,64,45,'yellow');stripe(116,78,26,6,'lav');stripe(116,89,26,6,'coral')
text(91,108,'PAPER COMMUNICATOR',3,'Bold','yellow',True)
phone(13,130,20,'yellow');cloud(127,128,47,23,'mint');ellipse(11,21,9,9,'coral');ellipse(25,21,9,9,'lav');ellipse(39,21,9,9,'yellow')
endface(182,180);text(17,237,'底面无孔；贴膜不跨底板与侧板接缝。',3);finish();c.save()
# Expected face coverage: 3 front surfaces + 2 sides + back + top + base = 8.
assert len(bounds)==8 and page==6
assert abs(sum([frontH,deckH,speakerH])-L)<1e-8
(R/'source/print_manifest.json').write_text(json.dumps(dict(paper='US Letter',paper_mm=[215.9,279.4],pages=6,scale_factor=SCALE,face_panels=[(pg,n,OFFSET_X+x*SCALE,OFFSET_Y+y*SCALE,w*SCALE,h*SCALE) for pg,n,x,y,w,h in bounds],front_segments_mm=[frontH,deckH,speakerH],source_geometry='actual cutting/parts/*.svg',instructions='Print actual size 100%, not fit. Cut outer edges. Apply to each face, then trim film over actual cardboard openings. No precision speaker dot holes.'),ensure_ascii=False,indent=2))
# Extra color extent, not a claim that unmeasured new apertures fit.
assert sx-18.3>0 and sx+18.3<182 and sy-24.3>0 and sy+24.3<deckH
assert jx-28>0 and jx+28<182 and jy-28>0 and jy+28<deckH
assert tx-17.8>0 and tx+17.8<182 and ty-16.3>0 and ty+16.3<deckH
(R/'source/svg_geometry.json').write_text(json.dumps(P,ensure_ascii=False,indent=2))
print('Created 6-page full-face print, uniform factor 135/182; unscaled 100mm ruler.')
