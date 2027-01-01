import sys, numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFilter
sys.path.insert(0,'/home/claude/noa-media/tools'); import v3
W,H=1080,1920
ph=ImageOps.exif_transpose(Image.open('/home/claude/noa-media/footage/stills/IMG_0582_15.2.jpg')).convert('RGB')
sc=max(W/ph.width,H/ph.height); ph=ph.resize((int(ph.width*sc)+1,int(ph.height*sc)+1),Image.LANCZOS)
ox=int((ph.width-W)*float(sys.argv[1])); im=ph.crop((ox,0,ox+W,H))
a=np.asarray(im).astype(np.float32); a=a*np.array([1.03,1.0,0.96])*0.97+4
im=Image.fromarray(np.clip(a,0,255).astype(np.uint8)).convert('RGBA')
cx,cy=int(sys.argv[2]),int(sys.argv[3])
cl=Image.new('RGBA',(W,H),(0,0,0,0)); ImageDraw.Draw(cl).ellipse((cx-420,cy-200,cx+420,cy+200),fill=(18,12,20,135))
im.alpha_composite(cl.filter(ImageFilter.GaussianBlur(70)))
d=ImageDraw.Draw(im)
def ct(t,f,y,fill,lab=False):
    w=d.textlength(t,font=f); v3.shadow_text(im,(cx-w/2,y),t,f,fill=fill,blur=6 if lab else 10,alpha=140 if lab else 170)
y=cy-210
ct(' '.join('7 DAYS OF POSTURE'),v3.serif(30,600),y,v3.GOLD+(255,),True)
ft=v3.serif(104,500); ct('Day 3',ft,y+50,(255,250,242,255)); ct('Strong back',v3.serif(84,500),y+165,(255,250,242,255))
fi=v3.serif(46,500,True); ct('one calm move a day',fi,y+275,(250,240,225,255))
im.convert('RGB').save('cover.jpg',quality=92); im.convert('RGB').resize((540,960)).save('/tmp/cv66.jpg')
