import sys, numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFilter
sys.path.insert(0,'/home/claude/noa-media/tools'); import v3
W,H=1080,1920
ph=ImageOps.exif_transpose(Image.open('/mnt/user-data/attachments/f290a742-cf81-56a3-8718-9fd9fb7e623a/0fcd8ead-IMG_0602.jpeg')).convert('RGB')
# seated upright photo, extended upward with a soft blurred wall so text sits above her head
sc=W/ph.width; ph=ph.resize((W,int(ph.height*sc)),Image.LANCZOS)   # 1080x1440
top=int(sys.argv[1]) if len(sys.argv)>1 else 520
im=Image.new('RGB',(W,H))
strip=ph.crop((0,0,W,260)).resize((W,top+80),Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
im.paste(strip,(0,0)); 
mask=Image.linear_gradient('L').resize((W,160))  # blend seam
im.paste(ph,(0,top))
seam=ph.crop((0,0,W,160)); blur=strip.crop((0,top,W,top+80)).resize((W,160))
im.paste(Image.composite(seam,blur,mask),(0,top))
a=np.asarray(im).astype(np.float32); a=a*np.array([1.03,1.0,0.96])*0.97+4
g=np.linspace(0.62,1.0,top+160)[:,None,None]; a[:top+160]*=g   # darker top for readable text
im=Image.fromarray(np.clip(a,0,255).astype(np.uint8)).convert('RGBA')
cx,cy=W//2,430
d=ImageDraw.Draw(im)
def ct(t,f,y,fill,lab=False):
    w=d.textlength(t,font=f); v3.shadow_text(im,(cx-w/2,y),t,f,fill=fill,blur=6 if lab else 10,alpha=140 if lab else 170)
y=cy-150
ct(' '.join('7 DAYS OF POSTURE'),v3.serif(30,600),y,v3.GOLD+(255,),True)
ct('Day 3 · Strong back',v3.serif(84,500),y+50,(255,250,242,255))
ct('sit tall, breathe easy',v3.serif(46,500,True),y+160,(250,240,225,255))
im.convert('RGB').save('cover.jpg',quality=92); im.convert('RGB').resize((540,960)).save('/tmp/cv66.jpg')
