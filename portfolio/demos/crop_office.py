"""Cut the drawings from draw_office.py into the pictures used by the two compositions.

Usage: python crop_office.py <demos folder>   (run from the folder holding redline/ and tabular/)
"""
import sys
from pathlib import Path
from PIL import Image
import numpy as np
R=Path(sys.argv[1])
def dark(i,t=200): return np.array(i.convert('RGB')).astype(int).min(2)<t
op=lambda n: Image.open(n).convert('RGB')
c,m,r=op('redline/contract.png'),op('redline/marked.png'),op('redline/received.png')
def anchor(i,y0,y1,x0):  # left edge of the title
    a=dark(i)[y0:y1,x0:1700]; return x0+int(np.where(a.any(0))[0][0])
xc=anchor(c,153,223,100); xm=anchor(m,790,843,100)
s=(1348-891)/(896-286)
b=Image.new('RGB',m.size,'white'); cs=c.resize((round(c.width*s),round(c.height*s)),Image.LANCZOS)
b.paste(cs,(round(xm-xc*s),round(891-286*s)))
box=(60,872,1735,1405)
e=R/'word-redline/evidence'
b.crop(box).save(e/'page-before.png'); m.crop(box).save(e/'page-marked.png')
a=np.array(m).astype(int); reg=a[1100:1300,1700:2481]; pink=(reg[:,:,0]-reg[:,:,2]>12)
ys,xs=np.where(pink); ys=ys[xs>20]; xs=xs[xs>20]
cb=(1812,1100+int(np.percentile(ys,1))-4,2481,1100+int(np.percentile(ys,99))+5); print('comment',cb)
m.crop(cb).save(e/'comment.png')
r.crop((60,250,2330,1075)).save(e/'page-reply.png')
e=R/'tabular-review/evidence'
for n in('terms','evidence'):
    i=op(f'tabular/{n}.png'); d=dark(i); ys,xs=np.where(d); bb=(int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1)
    i=i.crop(bb); d=dark(i,120)
    rows=[y for y in range(i.height) if d[y].mean()>.9]; cols=[x for x in range(i.width) if d[:,x].mean()>.9]
    print(n,i.size,rows[:3],rows[-3:],cols); i.save(f'tabular/{n}-crop.png')
i=Image.open('tabular/terms-crop.png'); i.save(e/'table.png')
i=Image.open('tabular/evidence-crop.png'); i.crop((717,56,i.width,i.height)).save(e/'trace.png')
for p in sorted(R.glob('word-redline/evidence/*.png'))+sorted(e.glob('*.png')): print(p.name,Image.open(p).size,p.stat().st_size)
e=R/'word-redline/evidence'; Image.open(e/'page-reply.png').crop((107,625,2247,825)).save(e/'reply-clause-5.png')
