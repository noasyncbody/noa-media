"""v3 premium style (NOA, 22 Dec 2026): full-bleed footage, warm film grade, soft crossfades,
thin serif titles (Cormorant Garamond), subtitles in serif italic, optional 'fact pause' shot,
full-bleed photo cover with a small elegant title."""
import json, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import noa
W, H = 1080, 1920
CREAM, GOLD, BROWN = (246, 240, 230), (201, 164, 103), (43, 30, 23)
GRADE = ("eq=saturation=0.86:contrast=0.96:gamma=1.02,"
         "colorbalance=rs=0.035:gs=0.01:bs=-0.04:rm=0.03:gm=0.005:bm=-0.03:rh=0.02:bh=-0.02,"
         "curves=all='0/0.035 0.5/0.5 1/0.965',noise=alls=5:allf=t,vignette=angle=PI/5.5")


def serif(size, weight=400, italic=False):
    f = ImageFont.truetype(os.path.join(HERE, 'fonts', 'CormorantGaramond-Italic[wght].ttf' if italic else 'CormorantGaramond[wght].ttf'), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def shadow_text(im, xy, text, f, fill=(255, 255, 255), blur=10, alpha=150, accent=None):
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    ds.text((xy[0] + 2, xy[1] + 3), text, font=f, fill=(0, 0, 0, alpha))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(im).text(xy, text, font=f, fill=fill)


def lines_for(text, f, maxw):
    d = ImageDraw.Draw(Image.new('L', (1, 1))); out = []
    for para in text.split('\n'):
        cur = ''
        for w in para.split():
            t = (cur + ' ' + w).strip()
            if cur and d.textlength(t, font=f) > maxw: out.append(cur); cur = w
            else: cur = t
        out.append(cur)
    return out


def title_png(o, path):
    """o: {text, y, size, italic, label} centred serif title with soft shadow, no box."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    y = o.get('y', 150)
    if o.get('label'):
        fl = serif(30, 600); lab = '  '.join(o['label'].upper())
        lw = d.textlength(lab, font=fl); shadow_text(im, (o.get('cx', W / 2) - lw / 2, y), lab, fl, fill=GOLD + (255,), blur=6, alpha=120); y += 52
    f = serif(o.get('size', 92), o.get('weight', 500), o.get('italic', False))
    for ln in lines_for(o['text'], f, o.get('maxw', 900)):
        lw = d.textlength(ln, font=f); x = o.get('cx', W / 2) - lw / 2
        if o.get('sub'):
            cl = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(cl).text((x, y), ln, font=f, fill=(20, 14, 10, 150), stroke_width=14, stroke_fill=(20, 14, 10, 150))
            im.alpha_composite(cl.filter(ImageFilter.GaussianBlur(16)))
            ImageDraw.Draw(im).text((x, y), ln, font=f, fill=(255, 250, 242), stroke_width=1, stroke_fill=(40, 30, 22))
        else:
            shadow_text(im, (x, y), ln, f)
        y += int(f.size * 1.05)
    if o.get('note'):
        fn = serif(o.get('note_size', 52), 500, True); y += 10
        for ln in lines_for(o['note'], fn, o.get('maxw', 900)):
            lw = d.textlength(ln, font=fn); x = o.get('cx', W / 2) - lw / 2
            cl = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(cl).text((x, y), ln, font=fn, fill=(20, 14, 10, 140), stroke_width=12, stroke_fill=(20, 14, 10, 140))
            im.alpha_composite(cl.filter(ImageFilter.GaussianBlur(14)))
            ImageDraw.Draw(im).text((x, y), ln, font=fn, fill=(255, 246, 232))
            y += int(fn.size * 1.1)
    im.save(path)


def fact_frame(o, bg, path):
    """Fact pause: blurred, darkened footage frame + big serif number + line + source."""
    im = bg.convert('RGB').resize((W, H)).filter(ImageFilter.GaussianBlur(28))
    im = Image.blend(im, Image.new('RGB', (W, H), (30, 22, 16)), 0.55).convert('RGBA'); d = ImageDraw.Draw(im)
    fl = serif(30, 600); lab = '  '.join(o.get('label', 'DID YOU KNOW').upper()); lw = d.textlength(lab, font=fl)
    d.text(((W - lw) / 2, 560), lab, font=fl, fill=GOLD)
    fb = serif(o.get('big_size', 230), 500); bw = d.textlength(o['big'], font=fb)
    d.text(((W - bw) / 2, 620), o['big'], font=fb, fill=CREAM)
    y = 620 + int(fb.size * 1.1)
    d.line(((W - 120) / 2, y, (W + 120) / 2, y), fill=GOLD, width=2); y += 40
    ft = serif(58, 500)
    for ln in lines_for(o['text'], ft, 860):
        tw = d.textlength(ln, font=ft); d.text(((W - tw) / 2, y), ln, font=ft, fill=CREAM); y += 70
    fs = serif(32, 500, True); y += 24
    for ln in lines_for(o['source'], fs, 860):
        sw = d.textlength(ln, font=fs); d.text(((W - sw) / 2, y), ln, font=fs, fill=(200, 185, 165)); y += 40
    im.convert('RGB').save(path, quality=95)


def seg_full(s, out):
    src = s['f']; tm = noa.TM + ',' if noa.is_hdr(src) else ''
    z, cx, cy = s.get('z', 1.0), s.get('cx', 0.5), s.get('cy', 0.5)
    crop = (f"crop=w='min(iw,ih*9/16)/{z}':h='min(ih,iw*16/9)/{z}':"
            f"x='max(0,min(iw-ow,iw*{cx}-ow/2))':y='max(0,min(ih-oh,ih*{cy}-oh/2))'")
    sp = s.get('speed', 1.0); pts = f",setpts=PTS/{sp}" if sp != 1.0 else ''
    vf = f"{tm}{crop},scale={W}:{H}:flags=lanczos,setsar=1{pts},fps=30,{GRADE}{SPEC_ISO.get('post','')},format=yuv420p"
    noa.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', str(s['ss']), '-i', src, '-t', str(s['dur'] * sp),
             '-vf', vf, '-an', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', out])
    if s.get('iso', SPEC_ISO.get('on')):
        import subj, shutil; tmp = out + '.iso.mp4'
        subj.video(out, tmp, dark=s.get('iso_dark', SPEC_ISO.get('dark', 0.45))); shutil.move(tmp, out)


def frame_at(src, ss, path):
    tm = noa.TM + ',' if noa.is_hdr(src) else ''
    noa.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', str(ss), '-i', src, '-frames:v', '1',
             '-vf', f"{tm}crop=w='min(iw,ih*9/16)':h='min(ih,iw*16/9)',scale={W}:{H}", path])


SPEC_ISO = {}

def reel(spec, out):
    sp = json.load(open(spec)); wd = tempfile.mkdtemp(); X = sp.get('xfade', 0.4)
    SPEC_ISO.clear(); SPEC_ISO.update({'on': sp.get('iso', False), 'dark': sp.get('iso_dark', 0.45), 'post': (',' + sp['post']) if sp.get('post') else ''})
    parts, durs = [], []
    for i, s in enumerate(sp['shots']):
        p = f'{wd}/s{i}.mp4'
        if s.get('type') == 'fact':
            frame_at(s['f'], s['ss'], f'{wd}/fb{i}.jpg'); fact_frame(s, Image.open(f'{wd}/fb{i}.jpg'), f'{wd}/fact{i}.jpg')
            noa.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-loop', '1', '-i', f'{wd}/fact{i}.jpg', '-t', str(s['dur']),
                     '-vf', "zoompan=z='1+0.0006*on':d=1:s=1080x1920:fps=30,format=yuv420p", '-c:v', 'libx264', '-crf', '17', p])
        else:
            seg_full(s, p)
        parts.append(p); durs.append(s['dur'])
        print('part',i,subprocess.run(['ffprobe','-v','0','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout.strip(), file=sys.stderr)
    # start times with crossfades (hard cut when shot has 'cut': true)
    starts = [0.0]
    for k in range(1, len(parts)):
        x = 0.04 if sp['shots'][k].get('cut') else X
        starts.append(starts[-1] + durs[k - 1] - x)
    total = starts[-1] + durs[-1]
    acc = parts[0]
    for k in range(1, len(parts)):
        x = 0.04 if sp['shots'][k].get('cut') else X; nxt = f'{wd}/acc{k}.mp4'
        noa.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-i', acc, '-i', parts[k], '-filter_complex',
                 f"[0:v]settb=AVTB,fps=30,format=yuv420p[a];[1:v]settb=AVTB,fps=30,format=yuv420p[b];[a][b]xfade=transition=fade:duration={x}:offset={starts[k]:.3f}[v]",
                 '-map', '[v]', '-c:v', 'libx264', '-crf', '16', '-preset', 'fast', nxt])
        acc = nxt
    ins = ['-i', acc]; fc = ''; last = '0:v'
    n = 1
    for j, o in enumerate(sp.get('ov', [])):
        png = f'{wd}/o{j}.png'; title_png(o, png)
        ins += ['-loop', '1', '-t', str(total), '-i', png]
        t0 = starts[o['shot']] + o.get('d0', 0.15) if 'shot' in o else o['t0']
        t1 = (starts[o['shot']] + durs[o['shot']] - o.get('d1', 0.2)) if 'shot' in o else o['t1']
        fd = o.get('fade', 0.35)
        fade = (f"fade=t=in:st={t0}:d={fd}:alpha=1," if t0 > 0.05 else '') + f"fade=t=out:st={t1 - fd}:d={fd}:alpha=1"
        fc += f"[{n + j}:v]format=rgba,{fade}[f{j}];[{last}][f{j}]overlay=0:0:enable='between(t,{t0},{t1})'[x{j}];"; last = f'x{j}'
    a = n + len(sp.get('ov', []))
    sys.path.insert(0, HERE); import music2
    acc = [starts[k] for k in sp.get('accents', [])]
    music2.make(f'{wd}/m.wav', total, sp.get('bpm', 76), sp.get('seed', 5), acc, sp.get('key', 62))
    ins += ['-i', f'{wd}/m.wav']
    vsh = []
    for k, s in enumerate(sp['shots']):
        if s.get('voice'): vsh.append((k, {'f': s['f'], 'ss': s['ss'], 'dur': s['dur'], 'at': 0}))
        if s.get('vo'): vsh.append((k, dict(s['vo'], at=s['vo'].get('at', 0.2))))
    if vsh:
        dl = []
        for idx, (k, s) in enumerate(vsh):
            vp = f'{wd}/va{idx}.wav'
            noa.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', str(s['ss']), '-i', s['f'], '-t', str(s['dur']), '-vn',
                     '-af', f"highpass=f=80,afade=t=in:d=0.05,afade=t=out:st={max(0, s['dur'] - 0.1)}:d=0.1",
                     '-ar', '44100', '-ac', '2', vp])
            ins += ['-i', vp]; ms = int((starts[k] + s['at']) * 1000)
            fc += f"[{a + 1 + idx}:a]adelay={ms}|{ms},apad=whole_dur={total}[d{idx}];"; dl.append(f'[d{idx}]')
        duck = '+'.join(f"between(t,{starts[k] + s['at']},{starts[k] + s['at'] + s['dur']})" for k, s in vsh)
        fc += (f"{''.join(dl)}amix=inputs={len(dl)}:normalize=0,loudnorm=I=-16:TP=-2,volume=1.6[vo];"
               f"[{a}:a]volume='if({duck},{sp.get('music_under_voice', 0.1)},1)':eval=frame[mu];"
               f"[mu][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=11[au]")
    else:
        fc += f"[{a}:a]loudnorm=I=-15:TP=-1.5:LRA=11[au]"
    noa.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', *ins, '-filter_complex', fc, '-map', f'[{last}]', '-map', '[au]',
             '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-r', '30',
             '-c:a', 'aac', '-b:a', '192k', '-t', f'{total:.3f}', '-movflags', '+faststart', out])
    print(out, round(total, 2), 's; starts', [round(c, 2) for c in starts])


def cover(spec, out):
    """Full-bleed photo, warm grade, small serif title low on the frame (grid-safe 240..1680)."""
    s = json.load(open(spec))
    ph = ImageOps.exif_transpose(Image.open(s['photo'])).convert('RGB')
    if s.get('crop'):
        c = s['crop']; ph = ph.crop((int(c[0]*ph.width), int(c[1]*ph.height), int(c[2]*ph.width), int(c[3]*ph.height)))
    sc = max(W / ph.width, H / ph.height); ph = ph.resize((int(ph.width * sc) + 1, int(ph.height * sc) + 1), Image.LANCZOS)
    ox = int((ph.width - W) * s.get('fx', 0.5)); oy = int((ph.height - H) * s.get('fy', 0.5))
    im = ph.crop((ox, oy, ox + W, oy + H))
    a = np.asarray(im).astype(np.float32)
    a = a * np.array([1.035, 1.0, 0.95]) * 0.97 + 6; g = a.mean(2, keepdims=True); a = g + (a - g) * 0.88
    yy = np.linspace(0, 1, H)[:, None, None]; grad = np.clip((yy - 0.52) / 0.48, 0, 1) ** 1.4
    a = a * (1 - 0.72 * grad) + np.array([28, 20, 14]) * 0.72 * grad
    if s.get('top_shade'):
        tg = np.clip(1 - yy / s['top_shade'], 0, 1) ** 1.2; a = a * (1 - 0.55 * tg) + np.array([28, 20, 14]) * 0.55 * tg
    im = Image.fromarray(a.clip(0, 255).astype('uint8')).convert('RGBA'); d = ImageDraw.Draw(im)
    y = s.get('y', 1260)
    if s.get('label'):
        fl = serif(32, 600); lab = '  '.join(s['label'].upper()); lw = d.textlength(lab, font=fl)
        d.text(((W - lw) / 2, y), lab, font=fl, fill=GOLD); y += 62
    ft = serif(s.get('title_size', 112), 500, s.get('italic', False))
    for ln in lines_for(s['title'], ft, 940):
        lw = d.textlength(ln, font=ft); shadow_text(im, ((W - lw) / 2, y), ln, ft, fill=CREAM + (255,)); y += int(ft.size * 1.02)
    if s.get('sub'):
        fs = serif(50, 500, True); y += 14
        for ln in lines_for(s['sub'], fs, 900):
            lw = d.textlength(ln, font=fs); d.text(((W - lw) / 2, y), ln, font=fs, fill=(225, 210, 190)); y += 60
    fb = serif(28, 600); br = '  '.join('SYNC BODY METHOD'); bw = d.textlength(br, font=fb)
    by = s.get('brand_y', 1610)
    if by == 'after': by = y + 40
    if by is not None: d.text(((W - bw) / 2, by), br, font=fb, fill=GOLD)
    im.convert('RGB').save(out, quality=94)
    g = im.convert('RGB').crop((0, 240, W, 1680)); g.save(out.replace('.jpg', '_grid.jpg'), quality=85)
    print(out)


if __name__ == '__main__':
    {'reel': reel, 'cover': cover}[sys.argv[1]](sys.argv[2], sys.argv[3])
