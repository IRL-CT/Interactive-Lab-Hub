from pathlib import Path
import math,json
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import letter
R=Path(__file__).resolve().parent.parent
SCALE=135/182
OFFSET_X=215.9*(1-SCALE)/2
OFFSET_Y=279.4*(1-SCALE)/2
pdfmetrics.registerFont(TTFont('CN','/System/Library/Fonts/Supplemental/Arial Unicode.ttf'))
pdfmetrics.registerFont(TTFont('Bold','/System/Library/Fonts/Supplemental/Arial Bold.ttf'))
pdfmetrics.registerFont(TTFont('Round','/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf'))
C={'green':'#185545','mint':'#AECBAF','coral':'#EE796C','yellow':'#F4BE4F','lav':'#C4A4D4','cream':'#FBF0D8','dark':'#174A3D','line':'#B8B8AC'}
c=canvas.Canvas(str(R/'实物缩放74.18pct-Letter独立元素.pdf'),pagesize=letter);c.setTitle('Escape Together V8 - Printable Cut-paper Decals A4 100%');bounds=[];page=0

def color(s):return HexColor(C.get(s,s))
def text(*args,**kwargs):pass
def rect(x,y,w,h,fill,r=0,stroke=None):
 c.setFillColor(color(fill));c.setStrokeColor(color(stroke or fill));c.setLineWidth(.16)
 if r:c.roundRect(x,y,w,h,r,fill=1,stroke=int(stroke is not None))
 else:c.rect(x,y,w,h,fill=1,stroke=int(stroke is not None))
def ellipse(x,y,w,h,fill):c.setFillColor(color(fill));c.ellipse(x,y,x+w,y+h,fill=1,stroke=0)
def poly(pts,fill):
 c.setFillColor(color(fill));p=c.beginPath();p.moveTo(*pts[0])
 for pt in pts[1:]:p.lineTo(*pt)
 p.close();c.drawPath(p,fill=1,stroke=0)
def path(commands,fill):
 c.setFillColor(color(fill));p=c.beginPath()
 for op,a in commands:
  getattr(p,op)(*a)
 c.drawPath(p,fill=1,stroke=0)
def guide_rect(x,y,w,h,r=0):
 c.saveState();c.setDash(.7,.6);c.setStrokeColor(color('line'));c.setLineWidth(.15)
 if r:c.roundRect(x,y,w,h,r,fill=0,stroke=1)
 else:c.rect(x,y,w,h,fill=0,stroke=1)
 c.restoreState()
def register(name,x,y,w,h):
 assert x>=10 and y>=10 and x+w<=205.9 and y+h<=265,(name,x,y,w,h)
 for pp,nn,xx,yy,ww,hh in bounds:
  if pp==page:assert x+w<=xx or xx+ww<=x or y+h<=yy or yy+hh<=y,(name,nn)
 bounds.append((page,name,x,y,w,h))
def banner(x,y,w,h,fill,label,txtcolor='dark',fs=4):
 poly([(x+2,y),(x+w-2,y+.5),(x+w,y+h/2),(x+w-2,y+h),(x+2,y+h-.4),(x,y+h/2)],fill)
 text(x+4,y+h*.69,label,fs,'Bold',txtcolor)
def phone(x,y,s,fill='yellow'):
 # Hand-cut receiver silhouette, no background square to cut around.
 pts=[(.16,.04),(.36,0),(.46,.18),(.35,.3),(.28,.29),(.35,.49),(.5,.65),(.64,.72),(.66,.64),(.78,.55),(.96,.68),(1,.88),(.85,1),(.63,.96),(.38,.8),(.18,.58),(.04,.31),(0,.16)]
 poly([(x+a*s,y+b*s) for a,b in pts],fill)
def tree(x,y,w,h,fill):
 rect(x+w*.45,y+h*.72,w*.1,h*.28,fill)
 poly([(x+w*.5,y),(x+w*.82,y+h*.34),(x+w*.68,y+h*.34),(x+w,y+h*.72),(x+w*.64,y+h*.72),(x+w*.64,y+h*.83),(x+w*.16,y+h*.83),(x+w*.16,y+h*.72),(x,y+h*.72),(x+w*.31,y+h*.34),(x+w*.18,y+h*.34)],fill)
def cloud(x,y,w,h,fill):
 path([('moveTo',(x,y+h)),('curveTo',(x-1,y+h*.4,x+w*.12,y+h*.3,x+w*.23,y+h*.45)),('curveTo',(x+w*.22,y-h*.05,x+w*.6,y-h*.12,x+w*.65,y+h*.4)),('curveTo',(x+w*.88,y+h*.16,x+w,y+h*.5,x+w,y+h)),('close',())],fill)
def bursts(x,y,s,fill):
 for pts in [[(0,.5),(.38,.35),(.43,.5)],[(.14,.09),(.49,.23),(.42,.32)],[(.14,.91),(.43,.68),(.49,.77)]]:poly([(x+a*s,y+b*s) for a,b in pts],fill)
def start(n,*args):
 global page
 page=n;c.saveState();c.translate(0,letter[1]);c.scale(mm,-mm);c.translate(OFFSET_X,OFFSET_Y);c.scale(SCALE,SCALE)
def finish():
 c.restoreState()
 c.saveState();c.translate(0,letter[1]);c.scale(mm,-mm)
 c.setStrokeColor(color('dark'));c.setLineWidth(.18);c.line(12,274,112,274);c.line(12,272.8,12,275.2);c.line(112,272.8,112,275.2)
 c.restoreState();c.showPage()
# Every colored piece is separate; all functional patches are solid so the
# user can trim to their adjusted cardboard openings after applying.
start(1)
register('扬声器黄色块',20,15,170,48);rect(20,15,170,48,'yellow',6)
register('摇杆黄色块_直径56',20,80,56,56);ellipse(20,80,56,56,'yellow')
register('扫描黄色块_36.6x48.6',95,82,36.6,48.6);rect(95,82,36.6,48.6,'yellow',2)
register('按钮珊瑚块_35.6x32.6',155,87,35.6,32.6);rect(155,87,35.6,32.6,'coral',2)
register('收音紫色块',20,155,72,30);rect(20,155,72,30,'lav',5)
register('摄像头底部绿色块',105,149,100,50);rect(105,149,100,50,'green',5)
register('走线口薄荷块',20,208,122,47);rect(20,208,122,47,'mint',4)
finish()
start(2)
register('电话主徽章',20,15,132,64);rect(20,15,132,64,'green',8);phone(54,24,45);poly([(111,38),(137,37),(135,43),(111,42)],'lav');poly([(111,49),(137,48),(135,54),(111,53)],'coral')
register('电话方徽章',165,15,39,39);rect(165,15,39,39,'green',4);phone(173,21,25)
register('电话独立大图标',165,67,25,25);phone(165,67,25)
register('电话独立小图标',185,118,20,20);phone(185,118,20)
register('背板长紫条',20,95,136,4);poly([(20,96),(156,95),(154,99),(20,98)],'lav')
register('底板长薄荷条',20,111,164,6);poly([(20,112),(184,111),(182,117),(20,116)],'mint')
for col,(xx,ww) in enumerate([(20,48),(85,38),(145,28)]):
 for row,fill in enumerate(['lav','yellow','coral']):
  yy=138+row*12;hh=7 if col==0 else 6;register(f'彩条_{ww}mm_{fill}',xx,yy,ww,hh);poly([(xx,yy+1),(xx+ww,yy),(xx+ww-2,yy+hh),(xx,yy+hh-1)],fill)
register('后部通风薄荷条',20,188,160,12);rect(20,188,160,12,'mint',3)
register('薄荷角贴左',20,219,16,11);poly([(20,219),(36,219),(20,230)],'mint')
register('薄荷角贴右',48,219,16,11);poly([(64,219),(48,230),(64,230)],'mint')
register('珊瑚几何角贴',80,215,32,14);poly([(80,229),(92,215),(103,229),(112,221),(112,229)],'coral')
register('紫色纸胶带贴',128,216,27,10);poly([(128,218),(131,216),(155,218),(153,226),(129,224)],'lav')
register('珊瑚纸胶带贴',170,216,27,10);poly([(170,218),(173,216),(197,218),(195,226),(171,224)],'coral')
register('黄色声波',20,243,23,21)
for a in [7,13,20]:
 c.saveState();c.setStrokeColor(color('yellow'));c.setLineWidth(2.2);c.setLineCap(1);p=c.beginPath();p.moveTo(20+a*.2,253.5-a*.45);p.curveTo(20+a*.85,253.5-a*.29,20+a*.85,253.5+a*.29,20+a*.2,253.5+a*.45);c.drawPath(p,stroke=1,fill=0);c.restoreState()
register('黄色声响三角组',65,240,25,25);bursts(65,240,25,'yellow')
finish()
start(3)
# Two mirrored ready-composed mountain groups; can also cut individual silhouettes.
for k,xx in enumerate([20,113]):
 register('山丘组合_'+str(k+1),xx,15,78,39)
 pts=[(0,39),(0,28),(16,17),(22,24),(38,0),(54,24),(63,16),(78,32),(78,39)]
 if k:pts=[(78-x,y) for x,y in pts]
 poly([(xx+x,15+y) for x,y in pts],'mint');poly([(xx+19,54),(xx+38,26),(xx+58,54)],'green');poly([(xx+33,33),(xx+38,26),(xx+44,35),(xx+39,33),(xx+37,35)],'cream')
register('完整侧面山丘',20,70,160,56)
poly([(20,126),(20,104),(52,70),(81,101),(110,79),(143,106),(160,90),(180,113),(180,126)],'mint');poly([(42,126),(83,85),(130,126)],'green');poly([(73,95),(83,85),(95,97),(85,93),(80,97)],'cream')
register('深绿大树',20,146,26,46);tree(20,146,26,46,'green')
register('深绿小树',59,154,22,37);tree(59,154,22,37,'green')
register('薄荷小树',94,164,18,27);tree(94,164,18,27,'mint')
register('珊瑚云',128,150,45,18);cloud(128,150,45,18,'coral')
register('紫色云',128,179,40,17);cloud(128,179,40,17,'lav')
register('薄荷大云',20,212,79,30);cloud(20,212,79,30,'mint')
register('薄荷小云',113,212,44,19);cloud(113,212,44,19,'mint')
register('黄色太阳',170,208,25,25)
pts=[]
for i in range(24):
 a=-math.pi/2+i*math.pi/12;r=12.5 if i%2==0 else 8.8;pts.append((182.5+r*math.cos(a),220.5+r*math.sin(a)))
poly(pts,'yellow')
register('珊瑚星星',172,243,21,21);pts=[]
for i in range(10):
 a=-math.pi/2+i*math.pi/5;r=10.5 if i%2==0 else 4.7;pts.append((182.5+r*math.cos(a),253.5+r*math.sin(a)))
poly(pts,'coral')
for j,fill in enumerate(['yellow','coral','mint','lav','green']):
 for k,diam in enumerate([6,9]):
  xx=20+j*24;yy=252 if k==0 else 237
  # second dots row begins clear of clouds by restricting its x region.
  if k==1:continue
  register(f'铆钉圆点_{fill}',xx,yy,diam,diam);ellipse(xx,yy,diam,diam,fill)
finish();c.save()
(R/'source/elements_manifest.json').write_text(json.dumps(dict(paper='US Letter',pages=3,print_scale='100%',control_color_margin='3mm extra per side preserved',scale_factor=SCALE,elements=[(pg,n,OFFSET_X+x*SCALE,OFFSET_Y+y*SCALE,w*SCALE,h*SCALE) for pg,n,x,y,w,h in bounds]),ensure_ascii=False,indent=2))
print(f'Created {len(bounds)} decoration groups at uniform 135/182 scale on 3 Letter sheets.')
