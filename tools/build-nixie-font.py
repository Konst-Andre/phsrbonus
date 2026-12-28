from pathlib import Path
import re, math
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path import parse_path
ROOT=Path(__file__).resolve().parent.parent
s=(ROOT/"assets/instrument.mjs").read_text()
digs={int(k):v for k,v in re.findall(r"(\d):'([^']+)'",s[s.index('const digs='):s.index('let seq=')])}
assert set(digs)==set(range(10))
class Sample(BasePen):
 def __init__(self):super().__init__(None);self.paths=[];self.cur=[]
 def _moveTo(self,p):self.cur=[p]
 def _lineTo(self,p):self.cur.append(p)
 def _qCurveToOne(self,p1,p2):
  p0=self.cur[-1]
  self.cur += [tuple((1-t)**2*p0[i]+2*(1-t)*t*p1[i]+t*t*p2[i] for i in (0,1)) for t in [j/16 for j in range(1,17)]]
 def _curveToOne(self,p1,p2,p3):
  p0=self.cur[-1]
  self.cur += [tuple((1-t)**3*p0[i]+3*(1-t)**2*t*p1[i]+3*(1-t)*t*t*p2[i]+t**3*p3[i] for i in (0,1)) for t in [j/16 for j in range(1,17)]]
 def _closePath(self):
  if self.cur[-1]!=self.cur[0]:self.cur.append(self.cur[0])
  self._endPath()
 def _endPath(self):
  if len(self.cur)>1:self.paths.append(self.cur)
  self.cur=[]
def circle(x,y,r,n=16):
 return [(x+math.cos(i*2*math.pi/n)*r,y+math.sin(i*2*math.pi/n)*r) for i in range(n)]
def stroke(paths,offset=5,width=3.05):
 pen=TTGlyphPen(None)
 def contour(coords):
  points=[(round((x+offset)*19),round((41-y)*19)) for x,y in coords]
  pen.moveTo(points[0])
  for p in points[1:]:pen.lineTo(p)
  pen.closePath()
 r=width/2
 for path in paths:
  # Capsules all have consistent winding in source coordinates. Rounded joins are circles.
  for a,b in zip(path,path[1:]):
   dx,dy=b[0]-a[0],b[1]-a[1]
   if math.hypot(dx,dy)<.0001:continue
   length=math.hypot(dx,dy);nx=-dy*r/length;ny=dx*r/length
   contour([(a[0]-nx,a[1]-ny),(b[0]-nx,b[1]-ny),(b[0]+nx,b[1]+ny),(a[0]+nx,a[1]+ny)])
  for x,y in path:contour(circle(x,y,r))
 glyph=pen.glyph()
 if glyph.numberOfContours>0:glyph.flags[0]|=0x40
 return glyph
glyphs={}; cmap={}; metrics={}
def add(name,char,paths,adv,offset=5,width=3.05):
 g=stroke(paths,offset,width);g.recalcBounds(glyphs)
 glyphs[name]=g;metrics[name]=(adv,getattr(g,'xMin',0))
 if char is not None:cmap[ord(char)]=name
add('.notdef',None,[],600);add('space',' ',[],260)
for k,v in digs.items():
 sample=Sample();parse_path(v,sample)
 add('digit'+str(k),str(k),sample.paths,620)
add('period','.',[[(4,38),(4,40)]],235,1)
add('comma',',',[[(7,37),(6,41),(3,44)]],250,0)
add('hyphen','-', [[(3,20),(16,20)]],330,1); add('minus','−',[[(3,20),(20,20)]],430,1)
add('emdash','—',[[(3,20),(29,20)]],650,1)
add('percent','%', [[(3,40),(25,2)],circle(7,11,5)+[(12,11)],circle(21,31,5)+[(26,31)]],630,1,width=2.5)
fb=FontBuilder(1000,isTTF=True)
fb.setupGlyphOrder(list(glyphs))
cmap[0xA0]='space';cmap[0x202F]='space'
fb.setupCharacterMap(cmap);fb.setupGlyf(glyphs);fb.setupHorizontalMetrics(metrics);fb.setupHorizontalHeader(ascent=850,descent=-200)
fb.setupNameTable({"familyName":"Nixie Wire","styleName":"Regular","uniqueFontIdentifier":"PhSR-Nixie-Wire-v1","fullName":"Nixie Wire Regular","psName":"NixieWire-Regular","version":"Version 1.0"})
fb.setupOS2(sTypoAscender=850,sTypoDescender=-200,usWinAscent=900,usWinDescent=220,sxHeight=600,sCapHeight=780)
fb.setupPost();fb.save(ROOT/'assets/fonts/nixie-wire.ttf')
print('font',(ROOT/'assets/fonts/nixie-wire.ttf').stat().st_size)
