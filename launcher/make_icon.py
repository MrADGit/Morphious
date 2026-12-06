"""Draws the Hey Claude app icon (a speech bubble holding a coral burst) as SVG pages for rendering."""
import math
FULL=[(0,1.00),(29,0.70),(61,0.90),(88,0.62),(121,0.96),(148,0.66),(181,0.86),(207,0.58),(240,0.98),(268,0.64),(299,0.84),(331,0.60)]
SIMPLE=[(0,1.0),(60,0.8),(120,1.0),(180,0.8),(240,1.0),(300,0.8)]
def ray(cx,cy,deg,length,w0,w1):
    a=math.radians(deg-90); ux,uy=math.cos(a),math.sin(a); px,py=-uy,ux
    p=lambda x,y,w,s:(x+px*w*s,y+py*w*s)
    bx,by=cx+ux*2,cy+uy*2; tx,ty=cx+ux*length,cy+uy*length
    b1,b2=p(bx,by,w0/2,1),p(bx,by,w0/2,-1); t1,t2=p(tx,ty,w1/2,1),p(tx,ty,w1/2,-1); r=w1/2
    return f'<path d="M{b1[0]:.1f} {b1[1]:.1f} L{t1[0]:.1f} {t1[1]:.1f} A{r:.1f} {r:.1f} 0 0 0 {t2[0]:.1f} {t2[1]:.1f} L{b2[0]:.1f} {b2[1]:.1f} Z"/>'
def pt(cx,cy,R,deg): a=math.radians(deg); return cx+R*math.cos(a),cy+R*math.sin(a)
def svg(simple):
    cx,cy,R=270,236,(196 if simple else 184)
    a=pt(cx,cy,R,118); b=pt(cx,cy,R,152); tip=(cx-R*0.98,cy+R*0.98); c1=(cx-R*0.62,cy+R*0.98); c2=(cx-R*0.95,cy+R*0.70)
    rays,w0,w1,ml=(SIMPLE,0.10,0.24,0.62) if simple else (FULL,0.05,0.13,0.66)
    burst="".join(ray(cx,cy,d,R*ml*f,R*w0,R*w1) for d,f in rays)
    return f'''<svg width="512" height="512" viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e3876a"/><stop offset="1" stop-color="#bf5639"/></linearGradient></defs>
<rect width="512" height="512" rx="{140 if simple else 112}" fill="url(#g)"/>
<g fill="#faf6ee"><circle cx="{cx}" cy="{cy}" r="{R}"/><path d="M{a[0]:.1f} {a[1]:.1f} Q {c1[0]:.1f} {c1[1]:.1f} {tip[0]:.1f} {tip[1]:.1f} Q {c2[0]:.1f} {c2[1]:.1f} {b[0]:.1f} {b[1]:.1f} Z"/></g>
<g fill="#d36a43">{burst}<circle cx="{cx}" cy="{cy}" r="{R*(0.12 if simple else 0.07):.1f}"/></g></svg>'''
for name,s in (("icon-full",False),("icon-simple",True)):
    open(name+".html","w",encoding="utf-8").write('<!doctype html><html><head><meta charset="utf-8"><style>*{margin:0}html,body{background:transparent;width:512px;height:512px;overflow:hidden}</style></head><body>'+svg(s)+'</body></html>')
