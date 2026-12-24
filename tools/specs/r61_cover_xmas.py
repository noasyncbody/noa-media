import sys, math, numpy as np, cairocffi as cairo
from PIL import Image, ImageOps, ImageDraw, ImageFilter
sys.path.insert(0,'/home/claude/noa-media/tools'); import v3
W,H=1080,1920
ph=ImageOps.exif_transpose(Image.open('/mnt/user-data/attachments/f290a742-cf81-56a3-8718-9fd9fb7e623a/735b2ee0-IMG_0619.jpeg')).convert('RGB')
sc=max(W/ph.width,H/ph.height); ph=ph.resize((int(ph.width*sc)+1,int(ph.height*sc)+1),Image.LANCZOS)
ox=int((ph.width-W)*0.62); im=ph.crop((ox,0,ox+W,H))
a=np.asarray(im).astype(np.float32); a=a*np.array([1.03,1.0,0.96])*0.98+4
im=Image.fromarray(np.clip(a,0,255).astype(np.uint8)).convert('RGBA')
# soft dark cloud behind text block on the right
cx0,cy0=815,520
cl=Image.new('RGBA',(W,H),(0,0,0,0)); ImageDraw.Draw(cl).ellipse((cx0-330,cy0-300,cx0+330,cy0+300),fill=(18,12,20,120))
im.alpha_composite(cl.filter(ImageFilter.GaussianBlur(80)))
d=ImageDraw.Draw(im)
def ctext(txt,f,y,fill,x=cx0,lab=False):
    w=d.textlength(txt,font=f)
    if lab: v3.shadow_text(im,(x-w/2,y),txt,f,fill=fill,blur=6,alpha=140)
    else: v3.shadow_text(im,(x-w/2,y),txt,f,fill=fill,blur=10,alpha=170)
fl=v3.serif(34,600); ctext('  '.join('CHRISTMAS EVE'),fl,330,v3.GOLD+(255,),lab=True)
ft=v3.serif(100,500)
ctext('4 moves.',ft,385,(255,250,242,255)); ctext('One flow.',ft,505,(255,250,242,255))
fi=v3.serif(46,500,True); ctext('2 calm minutes',fi,650,(250,240,225,255)); ctext('for your back',fi,705,(250,240,225,255))
# gold ornaments with cairo
surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); c=cairo.Context(surf)
gold=(0.86,0.72,0.45)
def star(x,y,r,a=1.0):
    c.save(); c.translate(x,y); c.set_source_rgba(*gold,a)
    for k in range(4):
        c.save(); c.rotate(k*math.pi/2); c.move_to(0,-r); c.curve_to(r*0.12,-r*0.12,r*0.12,-r*0.12,r*0.0,0); c.curve_to(-r*0.12,-r*0.12,-r*0.12,-r*0.12,0,-r); c.close_path(); c.fill(); c.restore()
    c.arc(0,0,r*0.12,0,2*math.pi); c.fill(); c.restore()
def snow(x,y,r,a=0.9):
    c.save(); c.translate(x,y); c.set_source_rgba(1,0.97,0.9,a); c.set_line_width(max(1.5,r*0.09)); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(6):
        c.save(); c.rotate(k*math.pi/3); c.move_to(0,0); c.line_to(0,-r); c.move_to(0,-r*0.6); c.line_to(r*0.22,-r*0.82); c.move_to(0,-r*0.6); c.line_to(-r*0.22,-r*0.82); c.stroke(); c.restore()
    c.restore()
# little gold tree line-art under text
tx,ty=1005,900
c.set_source_rgba(*gold,0.95); c.set_line_width(4); c.set_line_join(cairo.LINE_JOIN_ROUND)
c.save(); c.translate(tx,ty); c.scale(0.7,0.7); c.translate(-tx,-ty); c.move_to(tx,ty-70); c.line_to(tx-40,ty-15); c.line_to(tx-22,ty-15); c.line_to(tx-58,ty+35); c.line_to(tx+58,ty+35); c.line_to(tx+22,ty-15); c.line_to(tx+40,ty-15); c.close_path(); c.stroke()
c.move_to(tx,ty+35); c.line_to(tx,ty+58); c.stroke()
for (x,y,r) in [(tx-14,ty+5,5),(tx+18,ty-25,4),(tx+10,ty+22,5)]:
    c.arc(x,y,r,0,2*math.pi); c.fill()
c.restore(); star(tx,ty-64,17)
for (x,y,r,a) in [(640,300,14,0.8),(1045,300,11,0.7),(1010,640,16,0.8),(660,780,9,0.6),(880,820,10,0.6)]: star(x,y,r,a)
for (x,y,r,a) in [(700,250,18,0.55),(1020,470,14,0.5),(1040,560,12,0.45),(1030,1000,16,0.45)]: snow(x,y,r,a)
surf.flush()
buf=np.ndarray((H,W,4),np.uint8,surf.get_data()); rgba=buf[...,[2,1,0,3]].copy()
# un-premultiply
al=rgba[...,3:4].astype(np.float32)/255; rgb=np.where(al>0,rgba[...,:3]/np.maximum(al,1e-3),0).clip(0,255)
orn=Image.fromarray(np.concatenate([rgb,al*255],2).astype(np.uint8),'RGBA')
glow=orn.filter(ImageFilter.GaussianBlur(6)); im.alpha_composite(glow); im.alpha_composite(orn)
im.convert('RGB').save('cover_x.jpg',quality=92)
im.convert('RGB').resize((540,960)).save('/tmp/cvx.jpg')
