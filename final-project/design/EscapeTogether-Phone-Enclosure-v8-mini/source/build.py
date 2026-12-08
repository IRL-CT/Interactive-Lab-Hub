from pathlib import Path
import math,json,html,xml.etree.ElementTree as ET,zipfile
R=Path(__file__).resolve().parent.parent;C=R/'cutting'
for d in [C,C/'parts',C/'dxf',C/'sheets']:d.mkdir(exist_ok=True)
W,D,H,t=190,180,155,4
profile=[(0,0),(180,0),(180,155),(120,155),(100,90),(0,55)]
# Offset cross-section edges to the board mid-surface (2mm inward).
def intersect(p,u,q,v):
 cross=lambda a,b:a[0]*b[1]-a[1]*b[0]
 a=cross((q[0]-p[0],q[1]-p[1]),v)/cross(u,v)
 return(p[0]+a*u[0],p[1]+a*u[1])
def inset(poly,offset):
 edges=[]
 for a,b in zip(poly,poly[1:]+poly[:1]):
  u=(b[0]-a[0],b[1]-a[1]);L=math.hypot(*u);n=(-u[1]/L,u[0]/L);edges.append(((a[0]+offset*n[0],a[1]+offset*n[1]),u))
 return [intersect(*edges[i-1],*edges[i]) for i in range(len(poly))]
mid=inset(profile,2);B=mid[5];K=mid[4];front=(2,4);end=(K[0]+(151-K[1])*20/65,151)
segs=[(front,B),(B,K),(K,end)];lens=[math.dist(a,b) for a,b in segs];folds=[lens[0],sum(lens[:2])];skinL=sum(lens)
# Surface coordinates s from front bottom upward over the folded shell.
def distance_on_deck(y):return folds[0]+(y-B[0])/100*math.hypot(100,35)
def speaker_s(z):return folds[1]+(z-K[1])/65*math.hypot(20,65)
parts=[]
def part(n,cn,w,h,holes=[],outline=None,score=[]):
 parts.append(dict(name=n,cn=cn,w=w,h=h,holes=holes,outline=outline or [(0,0),(w,0),(w,h),(0,h)],score=score))
def rr(x,y,w,h):return['r',x,y,w,h]
def cc(x,y,r):return['c',x,y,r]
# Functional hole sizes unchanged. Coordinates on skin are true developed lengths.
holes=[cc(42,distance_on_deck(50),16),rr(130.7,distance_on_deck(78)-15.3,18.6,30.6),rr(132.2,distance_on_deck(33)-6.3,15.6,12.6)]
for row in range(5):
 for col in range(21):holes.append(cc(16+col*7.5,speaker_s(111)+row*7,2))
for i in range(7):holes.append(rr(61+i*9,14,4,18))
part('01_base','无孔底板',W-8,D)
# Side cut drawing uses z=H-v, front on left.
side=[(y,H-z) for y,z in profile]
part('02_left','斜轮廓左侧板',D,H,outline=side)
part('03_right','斜轮廓右侧板',D,H,outline=side)
part('04_folded_front','一体折面板：前板＋斜操作面＋后仰面',W-8,skinL,holes,score=folds)
part('05_camera_top','摄像头水平顶板',W-8,60)
part('06_back','可拆后板',W-8,H-8,[rr(56,96,110,35)]+[rr(15+i*14,55,9,4) for i in range(11)])
def shape(v):
 if v[0]=='r':_,x,y,w,h=v;return f'<rect x="{x:.4f}" y="{y:.4f}" width="{w:.4f}" height="{h:.4f}"/>'
 _,x,y,r=v;return f'<circle cx="{x:.4f}" cy="{y:.4f}" r="{r:.4f}"/>'
def geom(p):return '<polygon points="'+' '.join(f'{x:.4f},{y:.4f}' for x,y in p['outline'])+'"/>'+''.join(shape(x) for x in p['holes'])
def sv(w,h,b):return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.4f}mm" height="{h:.4f}mm" viewBox="0 0 {w:.4f} {h:.4f}">{b}</svg>'
def scores(p):return ''.join(f'<path d="M0 {s:.4f}H{p["w"]}"/>' for s in p['score'])
for p in parts:
 for typ,*a in p['holes']:
  if typ=='r':x,y,w,h=a;assert x>=0 and y>=0 and x+w<=p['w'] and y+h<=p['h']
  else:x,y,r=a;assert x-r>=0 and y-r>=0 and x+r<=p['w'] and y+r<=p['h']
 (C/'parts'/(p['name']+'.svg')).write_text(sv(p['w'],p['h'],f'<g id="CUT" fill="none" stroke="red" stroke-width=".1">{geom(p)}</g><g id="FOLD_GUIDE_DO_NOT_CUT" fill="none" stroke="blue" stroke-width=".1" stroke-dasharray="2 1">{scores(p)}</g>'))
 lines=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
 def polygon(pts):
  lines.extend(['0','POLYLINE','8','CUT','66','1','70','1'])
  for x,y in pts:lines.extend(['0','VERTEX','8','CUT','10',str(x),'20',str(-y),'30','0'])
  lines.extend(['0','SEQEND'])
 polygon(p['outline'])
 for typ,*a in p['holes']:
  if typ=='r':x,y,w,h=a;polygon([(x,y),(x+w,y),(x+w,y+h),(x,y+h)])
  else:x,y,r=a;lines.extend(['0','CIRCLE','8','CUT','10',str(x),'20',str(-y),'30','0','40',str(r)])
 for y in p['score']:lines.extend(['0','LINE','8','FOLD_GUIDE_DO_NOT_CUT','10','0','20',str(-y),'11',str(p['w']),'21',str(-y)])
 lines+=['0','ENDSEC','0','EOF'];(C/'dxf'/(p['name']+'.dxf')).write_text('\n'.join(lines)+'\n')
placements=[[(3,8,8),(0,198,8),(5,388,8),(1,198,196),(2,386,196),(4,8,skinL+16)]]
for n,items in enumerate(placements,1):
 bounds=[];body=''
 for idx,x,y in items:
  p=parts[idx];w,h=p['w'],p['h'];assert x+w<=592 and y+h<=392
  for xx,yy,ww,hh in bounds:assert x+w+8<=xx or xx+ww+8<=x or y+h+8<=yy or yy+hh+8<=y
  bounds.append((x,y,w,h));body+=f'<g transform="translate({x} {y})"><g id="CUT_{idx}" fill="none" stroke="red" stroke-width=".1">{geom(p)}</g><g id="FOLD_GUIDE_{idx}_DO_NOT_CUT" fill="none" stroke="blue" stroke-width=".1" stroke-dasharray="2 1">{scores(p)}</g></g>'
 (C/'sheets'/f'sheet_{n:02}.svg').write_text(sv(600,400,body))
manifest=dict(exterior_mm=[W,D,H],thickness_mm=t,parts=parts,folds_from_skin_front_bottom_mm=folds,folded_skin_length_mm=skinL,neutral_profile_yz_mm=mid,outer_profile_yz_mm=profile,placements=placements,deck_angle_degrees=math.degrees(math.atan2(35,100)),upper_face_tilt_degrees=math.degrees(math.atan2(20,65)),fit_status='Fold mid-surface layout, actual crease allowance and hardware fit require paperboard sample.')
(C/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
def tx(x,y,s,size=18,c='#234c44',bold=False):return f'<text x="{x}" y="{y}" font-family="PingFang SC,Arial,sans-serif" font-size="{size}" fill="{c}" font-weight="{"bold" if bold else "normal"}">{html.escape(s)}</text>'
def box(x,y,w,h,c,stroke='none'):return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" stroke="{stroke}"/>'
def poly(pts,c):return '<polygon points="'+' '.join(f'{x},{y}' for x,y in pts)+f'" fill="{c}" stroke="#466d62" stroke-width="1.4"/>'
def head(w,h):return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'+box(0,0,w,h,'#faf5eb')
def I(x,y,z):return(85+2.25*x+.85*y,650-.60*y-1.95*z)
def proj(pts,c):return poly([I(*v) for v in pts],c)
s=head(1320,900)+tx(30,45,'大哥大 V8 MINI｜所有盒体边长均小于20 cm',29,bold=True)+tx(30,79,'190宽 × 180深 × 155高 mm（不含摄像头）｜元件原尺寸，重新排布｜6个切割件',18)
s+=proj([(W,y,z) for y,z in profile],'#dedfcf')
s+=proj([(0,0,0),(W,0,0),(W,0,55),(0,0,55)],'#1c594a')
s+=proj([(0,0,55),(W,0,55),(W,100,90),(0,100,90)],'#d6e4cf')
s+=proj([(0,100,90),(W,100,90),(W,120,155),(0,120,155)],'#1c594a')
s+=proj([(0,120,155),(W,120,155),(W,180,155),(0,180,155)],'#fff2d8')
# Hole positions projected from exactly the developed face coordinates.
def skin_xyz(x,s):
 for k,(a,b) in enumerate(segs):
  start=sum(lens[:k])
  if s<=start+lens[k]+1e-7:
   u=(s-start)/lens[k];return(x+4,a[0]+u*(b[0]-a[0]),a[1]+u*(b[1]-a[1]))
 raise ValueError(s)
for hole in holes:
 if hole[0]=='c':
  _,x,ss,rad=hole
  if rad==16:
   s+=proj([skin_xyz(x+rad*math.cos(i*math.pi/16),ss+rad*math.sin(i*math.pi/16)) for i in range(32)],'#263e35')
   x0,y0,z0=skin_xyz(x,ss);s+=proj([(x0-2,y0,z0),(x0+2,y0,z0),(x0+2,y0-7,z0+24),(x0-2,y0-7,z0+24)],'#263e35');xx,yy=I(x0,y0-8,z0+32);s+=f'<circle cx="{xx}" cy="{yy}" r="21" fill="#263e35"/>'
  else:
   xx,yy=I(*skin_xyz(x,ss));s+=f'<circle cx="{xx}" cy="{yy}" r="2.8" fill="#f4ca65"/>'
 else:
  _,x,ss,w,h=hole;c='#ee6b65' if w==15.6 else '#263e35' if w==18.6 else '#f8e7c7';s+=proj([skin_xyz(x,ss),skin_xyz(x+w,ss),skin_xyz(x+w,ss+h),skin_xyz(x,ss+h)],c)
# Webcam original foot and body, not extra laser-cut pieces.
s+=proj([(50,123,156),(140,123,156),(140,168,156),(50,168,156)],'#263e35')
s+=proj([(60,130,167),(130,130,167),(130,130,192),(60,130,192)],'#263e35');xx,yy=I(95,130,179);s+=f'<circle cx="{xx}" cy="{yy}" r="8" fill="#8db6c6"/>'
for i,(a,b) in enumerate([('前部斜面：约19.3°','按钮靠前，扫描靠后；元件随斜面安装。'),('后部正面：后仰约17.1°','压低上半部，扬声器横放在内部。'),('摄像头仍用原折叠脚','放后侧60 mm深的水平顶板，无加高架。'),('盒体19 × 18 × 15.5 cm','加摄像头是否低于20cm，需确认原脚高度。')]):s+=tx(770,155+i*89,a,21,bold=True)+tx(770,186+i*89,b,17)
s+=tx(770,555,'真实侧面轮廓（前→后）',21,bold=True)
s+=poly([(790+1.9*y,795-1.35*z) for y,z in profile],'#dce6d7')+tx(785,831,'低前沿55 → 斜台后沿90 → 顶部155',18)+tx(785,861,'整深180；后仰面顶部Y=120',18)
s+=tx(30,747,'孔径沿用：摇杆D32；扫描18.6×30.6；按钮15.6×12.6。',18)+tx(30,784,'前壳一张纸板、两条压线，折出前板／斜台／后仰面，减少斜接零件。',18)+tx(30,821,'蓝线仅定位压折，不切穿；4mm纸板需先试折校准折弯余量。',18)+tx(30,858,'图中元件站立高度仅示意；Pi及扬声器的真实厚度、插头与活动间隙仍需试放。',17)
(R/'01-结构示意图.svg').write_text(s+'</svg>')
for no,items in enumerate(placements,1):
 s=head(1320,850)+tx(30,45,f'V8 MINI 图纸说明｜第{no}张｜红切割，蓝线压折',28,bold=True)+tx(30,78,'600×400 mm；蓝线不可切穿，建议导入后关闭加工，转印到纸板背面手工压线。',18)+box(30,110,840,560,'white','#bbb')+'<g transform="translate(30 110) scale(1.4)">'
 for idx,x,y in items:
  p=parts[idx];s+=f'<g transform="translate({x} {y})"><g fill="#e8e7d8" stroke="#b56457" stroke-width=".5">{geom(p)}</g><g fill="none" stroke="blue" stroke-width=".5" stroke-dasharray="2 1">{scores(p)}</g></g>'+tx(x+4,y+12,p['name'][:2]+' '+p['cn'],6.8,bold=True)
 s+='</g>'
 for j,(idx,_,_) in enumerate(items):
  p=parts[idx];s+=tx(900,155+j*60,p['name'][:2]+' '+('一体折面板' if idx==3 else p['cn']),18,bold=True)+tx(900,183+j*60,f'{p["w"]:.2f} × {p["h"]:.2f} mm',17)
 s+=tx(900,525,'04为一体折面板，含两个折痕。',18)+tx(900,563,'底板和侧板无绑带孔、加强条。',18)+tx(30,730,'折线距04前底边：'+f'{folds[0]:.2f}、{folds[1]:.2f} mm；展开长度{skinL:.2f} mm。',18)+tx(30,770,'展开依据板厚中面计算，实际瓦楞压缩与折弯半径需用废料试折校准后再定稿。',18)+'</svg>'
 (R/f'cutting-annotated-{no:02}.svg').write_text(s)
for f in list(R.glob('*.svg'))+list(C.rglob('*.svg')):ET.parse(f)
assert abs(sum(lens)-skinL)<1e-8 and len(parts)==6
print('PASS: same profile drives image/side parts; functional hole bounds; 6 pieces; 1 sheet with 8mm gaps; XML. Crease behavior and physical hardware fit unverified.')
print(json.dumps(dict(skin_length=skinL,folds=folds,deck_angle=manifest['deck_angle_degrees'],upper_tilt=manifest['upper_face_tilt_degrees'])))
