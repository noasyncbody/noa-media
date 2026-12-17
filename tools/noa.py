#!/usr/bin/env python3
"""NOA Sync Body Method reel toolkit (rebuilt 7 Dec 2026 after the workspace reset).

Usage:
  python3 noa.py reel spec.json out.mp4      # build a reel from a spec
  python3 noa.py cover spec.json out.jpg     # build a cover (Shorts / Instagram)
  python3 noa.py collage spec.json out.mp4   # build a Pinterest video collage

Style (NOA, 1 Dec): editorial cards in Inter, brown (43,30,23), gold (184,137,59),
cream (251,247,241); dark pills with gold accent words written as *word*.
Footage is iPhone HLG -> tonemapped to SDR. Text stays above y=1520 (social UI zone).
"""
import json, os, subprocess, sys, tempfile, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FD = '/usr/share/fonts/opentype/inter/'
BROWN, GOLD, CREAM = (43, 30, 23), (184, 137, 59), (251, 247, 241)
W, H = 1080, 1920
FG_W, FG_H, FG_X = 860, 1529, 110
TM = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
      "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


def font(w, s):
    return ImageFont.truetype(FD + {'b': 'Inter-Bold.otf', 'x': 'Inter-ExtraBold.otf', 's': 'Inter-SemiBold.otf',
                                     'm': 'Inter-Medium.otf', 'r': 'Inter-Regular.otf'}[w], s)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit('ffmpeg failed')


def is_hdr(f):
    o = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=color_transfer',
                        '-of', 'csv=p=0', f], capture_output=True, text=True).stdout
    return 'b67' in o or '2084' in o


# ---------- text helpers ----------
def tokens(text):
    """'a *gold* word' -> [(word, is_accent)]"""
    out = []
    for w in text.split(' '):
        acc = w.startswith('*') and '*' in w[1:]
        out.append((w.replace('*', ''), acc))
    return out


def wrap(text, f, maxw, d):
    lines, cur = [], []
    for w, a in tokens(text):
        test = ' '.join(x for x, _ in cur + [(w, a)])
        if cur and d.textlength(test, font=f) > maxw:
            lines.append(cur); cur = [(w, a)]
        else:
            cur.append((w, a))
    if cur: lines.append(cur)
    return lines


def draw_rich(d, x, y, line, f, col, acc=GOLD):
    for i, (w, a) in enumerate(line):
        s = w + (' ' if i < len(line) - 1 else '')
        d.text((x, y), s, font=f, fill=acc if a else col)
        x += d.textlength(s, font=f)


def line_w(d, line, f):
    return d.textlength(' '.join(w for w, _ in line), font=f)


def spaced(d, xy, text, f, fill, sp=4):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill); x += d.textlength(ch, font=f) + sp
    return x


def spaced_w(d, text, f, sp=4):
    return sum(d.textlength(c, font=f) + sp for c in text) - sp


# ---------- overlays (1080x1920 RGBA) ----------
def card(o, path):
    """o: {y, label, title, body, source, w}"""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cw = o.get('w', 900); x0 = (W - cw) // 2; pad = 46
    fl, ft, fb, fs = font('s', 28), font('x', o.get('title_size', 92)), font('m', 42), font('r', 27)
    blocks = []; h = pad
    if o.get('label'): blocks.append(('l', h)); h += 52
    tl = wrap(o['title'], ft, cw - 2 * pad, d) if o.get('title') else []
    for ln in tl: blocks.append(('t', h, ln)); h += int(ft.size * 1.08)
    if tl: h += 14
    bl = wrap(o['body'], fb, cw - 2 * pad, d) if o.get('body') else []
    for ln in bl: blocks.append(('b', h, ln)); h += int(fb.size * 1.32)
    if o.get('source'):
        h += 12; sl = wrap(o['source'], fs, cw - 2 * pad, d)
        for ln in sl: blocks.append(('s', h, ln)); h += int(fs.size * 1.35)
    h += pad - 8
    y0 = o['y']
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle(
        (x0 + 6, y0 + 12, x0 + cw + 6, y0 + h + 12), 34, fill=(0, 0, 0, 70))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(18))); d = ImageDraw.Draw(im)
    d.rounded_rectangle((x0, y0, x0 + cw, y0 + h), 34, fill=CREAM + (247,))
    for b in blocks:
        if b[0] == 'l':
            spaced(d, (x0 + pad, y0 + b[1]), o['label'].upper(), fl, GOLD, 5)
        elif b[0] == 't':
            draw_rich(d, x0 + pad, y0 + b[1], b[2], ft, BROWN)
        elif b[0] == 'b':
            draw_rich(d, x0 + pad, y0 + b[1], b[2], fb, BROWN)
        else:
            draw_rich(d, x0 + pad, y0 + b[1], b[2], fs, (120, 105, 95))
    if o.get('line'):
        d.line((x0 + pad, y0 + h - 30, x0 + pad + 90, y0 + h - 30), fill=GOLD, width=4)
    im.save(path)
    return h


def pill(o, path):
    """o: {y, text} dark translucent pill, centered, accent gold."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = font('s', o.get('size', 50)); lines = wrap(o['text'], f, 860, d)
    lh = int(f.size * 1.3); bw = max(line_w(d, l, f) for l in lines) + 76; bh = lh * len(lines) + 44
    x0 = (W - bw) / 2; y0 = o['y']
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 30, fill=BROWN + (205,))
    for i, l in enumerate(lines):
        draw_rich(d, (W - line_w(d, l, f)) / 2, y0 + 20 + i * lh, l, f, (255, 255, 255))
    im.save(path)


# ---------- footage ----------
def seg(src, ss, dur, z, cx, cy, out, freeze=0.0):
    """Crop a 9:16 window (zoom z, centre cx/cy as fractions) -> 1080x1920 with blurred backdrop."""
    tm = TM + ',' if is_hdr(src) else ''
    crop = (f"crop=w='min(iw,ih*9/16)/{z}':h='ih/{z}':"
            f"x='max(0,min(iw-ow,iw*{cx}-ow/2))':y='max(0,min(ih-oh,ih*{cy}-oh/2))'")
    tp = f",tpad=stop_mode=clone:stop_duration={freeze}" if freeze else ''
    fc = (f"[0:v]{tm}{crop},setsar=1,fps=30{tp},split[a][b];"
          f"[a]scale={W}:{H},boxblur=30:3,eq=brightness=-0.08:saturation=0.9[bg];"
          f"[b]scale={FG_W}:{FG_H}:flags=lanczos,unsharp=5:5:0.6[fg];"
          f"[bg][fg]overlay={FG_X}:0,eq=gamma=0.98:saturation=1.02,format=yuv420p[v]")
    run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', str(ss), '-i', src, '-t', str(dur + freeze),
         '-filter_complex', fc, '-map', '[v]', '-an', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', out])


# ---------- music: soft piano + pad, 2 quiet chimes ----------
def music(path, dur, bpm=92, accents=(), seed=7):
    sr = 44100; n = int(sr * dur); t = np.arange(n) / sr; rng = np.random.default_rng(seed)
    out = np.zeros(n)
    prog = [[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 59], [55, 59, 62, 65]]  # Am7 Fmaj7 Cmaj7 G7
    beat = 60 / bpm; bar = beat * 4
    f = lambda m: 440 * 2 ** ((m - 69) / 12)
    # pad
    for i in range(int(dur / bar) + 1):
        ch = prog[i % 4]; a, b = int(i * bar * sr), min(n, int((i + 1) * bar * sr + sr * 0.5))
        if a >= n: break
        tt = np.arange(b - a) / sr; env = np.minimum(1, tt / 0.8) * np.exp(-tt * 0.15)
        for m in ch:
            out[a:b] += 0.035 * env * (np.sin(2 * np.pi * f(m - 12) * tt) + 0.3 * np.sin(2 * np.pi * f(m - 12) * 2.003 * tt))
    # piano arpeggio, 8ths
    k = 0; tt0 = 0.0
    while tt0 < dur:
        ch = prog[int(tt0 / bar) % 4]; m = ch[[0, 2, 1, 3, 2, 1, 3, 2][k % 8]] + 12
        a = int(tt0 * sr); L = min(n - a, int(sr * 1.6)); tt = np.arange(L) / sr
        env = np.exp(-tt * 3.2) * np.minimum(1, tt / 0.004)
        v = 0.11 * (0.85 + 0.15 * rng.random())
        out[a:a + L] += v * env * (np.sin(2 * np.pi * f(m) * tt) + 0.35 * np.sin(2 * np.pi * 2 * f(m) * tt) * np.exp(-tt * 2)
                                   + 0.12 * np.sin(2 * np.pi * 3 * f(m) * tt) * np.exp(-tt * 4))
        tt0 += beat / 2; k += 1
    # soft low pulse on beats 1 and 3
    for i in range(int(dur / beat * 0.5) + 1):
        a = int(i * 2 * beat * sr)
        if a >= n: break
        L = min(n - a, int(sr * 0.5)); tt = np.arange(L) / sr
        out[a:a + L] += 0.10 * np.exp(-tt * 7) * np.sin(2 * np.pi * 55 * tt)
    # 2 quiet chime accents (NOA 30 Nov: few, soft)
    for ac in list(accents)[:2]:
        a = int(ac * sr)
        if a >= n: continue
        L = min(n - a, int(sr * 2.5)); tt = np.arange(L) / sr
        out[a:a + L] += 0.05 * np.exp(-tt * 1.8) * (np.sin(2 * np.pi * 1318.5 * tt) + 0.5 * np.sin(2 * np.pi * 1975.5 * tt))
    # fades + stereo widen
    fi, fo = int(sr * 0.3), int(sr * 1.2)
    out[:fi] *= np.linspace(0, 1, fi); out[-fo:] *= np.linspace(1, 0, fo)
    d = int(sr * 0.011); r = np.concatenate([np.zeros(d), out[:-d]])
    st = np.stack([out, 0.85 * r + 0.15 * out], 1); st /= max(1e-9, np.abs(st).max()) / 0.8
    import wave
    with wave.open(path, 'w') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((st * 32767).astype('<i2').tobytes())


def reel(spec, out):
    sp = json.load(open(spec)); wd = tempfile.mkdtemp(); parts = []; t = 0; cuts = []
    for i, s in enumerate(sp['shots']):
        p = f'{wd}/s{i}.mp4'
        seg(s['f'], s['ss'], s['dur'], s.get('z', 1.0), s.get('cx', 0.5), s.get('cy', 0.5), p, s.get('freeze', 0))
        parts.append(p); cuts.append(t); t += s['dur'] + s.get('freeze', 0)
    total = t
    open(f'{wd}/l.txt', 'w').write(''.join(f"file '{p}'\n" for p in parts))
    run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', f'{wd}/l.txt', '-c', 'copy', f'{wd}/v.mp4'])
    ins = ['-i', f'{wd}/v.mp4']; fc = ''; last = '0:v'
    for j, o in enumerate(sp['ov']):
        png = f'{wd}/o{j}.png'
        (card if o['type'] == 'card' else pill)(o, png)
        ins += ['-loop', '1', '-t', str(total), '-i', png]
        fade = (f"fade=t=in:st={o['t0']}:d=0.25:alpha=1," if o['t0'] > 0 else '') + f"fade=t=out:st={o['t1'] - 0.25}:d=0.25:alpha=1"
        fc += f"[{j + 1}:v]format=rgba,{fade}[f{j}];[{last}][f{j}]overlay=0:0:enable='between(t,{o['t0']},{o['t1']})'[x{j}];"
        last = f'x{j}'
    acc = [cuts[k] for k in sp.get('accents', [])]
    if sp.get('music_file'):   # a real track (e.g. Pixabay / YouTube Audio Library), trimmed + faded
        run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', str(sp.get('music_ss', 0)), '-i', sp['music_file'], '-t', str(total),
             '-af', f"afade=t=in:d=0.4,afade=t=out:st={total - 1.5}:d=1.5", '-ar', '44100', '-ac', '2', f'{wd}/m.wav'])
    elif sp.get('music', 'v2') == 'v2':
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import music2
        music2.make(f'{wd}/m.wav', total, sp.get('bpm', 84), sp.get('seed', 5), acc, sp.get('key', 62))
    else:
        music(f'{wd}/m.wav', total, sp.get('bpm', 92), acc, sp.get('seed', 7))
    ins += ['-i', f'{wd}/m.wav']; a = len(sp['ov']) + 1
    vsh = [(k, s) for k, s in enumerate(sp['shots']) if s.get('voice')]
    if vsh:   # shots with NOA speaking: keep their own sound, music ducked under the voice
        vparts = []
        for k, s in enumerate(sp['shots']):
            d = s['dur'] + s.get('freeze', 0); vp = f'{wd}/va{k}.wav'
            if s.get('voice'):
                run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', str(s['ss']), '-i', s['f'], '-t', str(d), '-vn',
                     '-af', f"highpass=f=80,afade=t=in:d=0.05,afade=t=out:st={max(0, d - 0.08)}:d=0.08,apad=whole_dur={d}",
                     '-ar', '44100', '-ac', '2', vp])
            else:
                run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', str(d), vp])
            vparts.append(vp)
        open(f'{wd}/va.txt', 'w').write(''.join(f"file '{p}'\n" for p in vparts))
        run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', f'{wd}/va.txt', f'{wd}/voice.wav'])
        ins += ['-i', f'{wd}/voice.wav']
        duck = '+'.join(f"between(t,{cuts[k]},{cuts[k] + s['dur'] + s.get('freeze', 0)})" for k, s in vsh)
        mv = sp.get('music_under_voice', 0.12)
        fc += (f"[{a}:a]volume='if({duck},{mv},1)':eval=frame[mu];[{a + 1}:a]loudnorm=I=-16:TP=-2,volume=1.6[vo];"
               f"[mu][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=11[au]")
    else:
        fc += f"[{a}:a]loudnorm=I=-15:TP=-1.5:LRA=11[au]"
    run(['ffmpeg', '-nostdin', '-y', '-v', 'error', *ins, '-filter_complex', fc, '-map', f'[{last}]', '-map', '[au]',
         '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-r', '30',
         '-c:a', 'aac', '-b:a', '192k', '-t', str(total), '-movflags', '+faststart', out])
    print(out, round(total, 2), 's; cuts', [round(c, 2) for c in cuts])


# ---------- cover ----------
def cover(spec, out):
    s = json.load(open(spec)); im = Image.new('RGB', (W, H), CREAM)
    from PIL import ImageOps
    ph = ImageOps.exif_transpose(Image.open(s['photo'])).convert('RGB')
    if s.get('crop'):
        c = s['crop']; ph = ph.crop((int(c[0]*ph.width), int(c[1]*ph.height), int(c[2]*ph.width), int(c[3]*ph.height)))
    pw = W; phh = int(ph.height * W / ph.width); ph = ph.resize((pw, phh), Image.LANCZOS)
    top = s.get('top', 1180); off = s.get('off', max(0, int(phh * s.get('fy', 0.3)) - top // 2))
    off = min(max(0, off), max(0, phh - top)); pt = s.get('pad_top', 0)
    im.paste(ph.crop((0, off, W, off + top - pt)), (0, pt))
    if pt:
        im.paste(ph.crop((0, off, W, off + 8)).resize((W, pt)).filter(ImageFilter.GaussianBlur(20)), (0, 0))
    # fade photo into cream
    a = np.array(im).astype(float); fh = 280
    ramp = (np.linspace(0, 1, fh) ** 1.5)[:, None, None]
    a[top - fh:top] = a[top - fh:top] * (1 - ramp) + np.array(CREAM)[None, None, :] * ramp
    im = Image.fromarray(a.clip(0, 255).astype('uint8'))
    d = ImageDraw.Draw(im); x = 70; y = top - 40
    spaced(d, (x, y), s['label'].upper(), font('s', 30), (140, 120, 105), 6); y += 58
    ts = s.get('title_size', 150)
    while d.textlength(s['title'].replace('*', ''), font=font('x', ts)) > W - 140: ts -= 4
    draw_rich(d, x, y - 10, tokens(s['title']), font('x', ts), BROWN); y += int(ts * 1.1)
    fsub = font('m', 46)
    for ln in wrap(s['sub'], fsub, W - 140, d):
        draw_rich(d, x, y, ln, fsub, BROWN); y += 60
    y += 22
    fc = font('s', 32); cx = x
    for c in s.get('chips', []):
        cw = d.textlength(c, font=fc) + 44
        d.rounded_rectangle((cx, y, cx + cw, y + 58), 29, outline=BROWN, width=2); d.text((cx + 22, y + 9), c, font=fc, fill=BROWN)
        cx += cw + 16
    y += 84
    d.line((x, y, x + 70, y), fill=GOLD, width=4); y += 26
    for ln in wrap(s.get('line', ''), font('s', 38), W - 140, d):
        draw_rich(d, x, y, ln, font('s', 38), BROWN); y += 50
    fy = min(max(y + 24, 1560), 1620)
    spaced(d, (x, fy), s.get('cta', 'TRY THIS FLOW'), font('b', 28), GOLD, 5)
    fw = spaced_w(d, 'SYNC BODY METHOD', font('s', 26), 5)
    spaced(d, (W - 70 - fw, fy + 2), 'SYNC BODY METHOD', font('s', 26), (110, 95, 85), 5)
    # badge
    if s.get('badge'):
        bs = 200; bx, by = W - 70 - bs, top - 40 - bs - 30
        d.rounded_rectangle((bx, by, bx + bs, by + bs), 26, fill=GOLD)
        big, small = s['badge']
        fb = 96
        while d.textlength(big, font=font('x', fb)) > bs - 30: fb -= 4
        d.text((bx + (bs - d.textlength(big, font=font('x', fb))) / 2, by + 30), big, font=font('x', fb), fill=(255, 255, 255))
        fsm = 26
        while d.textlength(small, font=font('b', fsm)) > bs - 24: fsm -= 1
        d.text((bx + (bs - d.textlength(small, font=font('b', fsm))) / 2, by + 140), small, font=font('b', fsm), fill=(255, 255, 255))
    im.save(out, quality=92)
    g = im.crop((0, 240, W, 1680)).resize((360, 480)); g.save(out.replace('.jpg', '_grid.jpg'))
    print(out, 'footer y', fy)


# ---------- Pinterest collage 1000x1500 ----------
def collage(spec, out):
    s = json.load(open(spec)); wd = tempfile.mkdtemp(); PW, PH = 1000, 1500
    bg = Image.new('RGB', (PW, PH), CREAM); d = ImageDraw.Draw(bg); x = 60
    spaced(d, (x, 52), s['label'].upper(), font('s', 26), GOLD, 5)
    d.text((x, 88), s['title'], font=font('x', 84), fill=BROWN)
    y = 196
    for ln in wrap(s['sub'], font('m', 36), PW - 120, d):
        draw_rich(d, x, y, ln, font('m', 36), BROWN); y += 48
    cw, ch, gx, gy0 = 420, 428, 40, y + 26
    pos = [(60 + (k % 2) * (cw + gx // 2 * 1), gy0 + (k // 2) * (ch + 20)) for k in range(4)]
    pos = [(60 + (k % 2) * (cw + 40), gy0 + (k // 2) * (ch + 20)) for k in range(4)]
    cy2 = gy0 + 2 * ch + 20 + 26
    # science card
    d.rounded_rectangle((40, cy2, PW - 40, cy2 + 190), 26, fill=(255, 255, 255))
    spaced(d, (76, cy2 + 26), s['fact_label'].upper(), font('s', 24), GOLD, 5)
    yy = cy2 + 62
    for ln in wrap(s['fact'], font('s', 32), PW - 150, d)[:2]:
        draw_rich(d, 76, yy, ln, font('s', 32), BROWN); yy += 42
    d.text((76, yy + 4), s['source'], font=font('r', 22), fill=(120, 105, 95))
    spaced(d, (x, PH - 56), 'FIRST LESSON FREE', font('b', 26), GOLD, 5)
    fw = spaced_w(d, 'SYNC BODY METHOD', font('s', 24), 5)
    spaced(d, (PW - 60 - fw, PH - 54), 'SYNC BODY METHOD', font('s', 24), (110, 95, 85), 5)
    bg.save(f'{wd}/bg.png')
    # label overlays per cell
    lab = Image.new('RGBA', (PW, PH), (0, 0, 0, 0)); dl = ImageDraw.Draw(lab)
    for (px, py), c in zip(pos, s['cells']):
        f = font('s', 26); tw = dl.textlength(c['label'], font=f)
        dl.rounded_rectangle((px + 14, py + ch - 62, px + 14 + tw + 32, py + ch - 16), 22, fill=BROWN + (200,))
        dl.text((px + 30, py + ch - 56), c['label'], font=f, fill=(255, 255, 255))
    lab.save(f'{wd}/lab.png')
    mask = Image.new('L', (cw, ch), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), 24, fill=255); mask.save(f'{wd}/mask.png')
    dur = s.get('dur', 5); nm = len(s['cells'])
    ins = ['-loop', '1', '-t', str(dur), '-i', f'{wd}/bg.png']
    for c in s['cells']:
        ins += ['-ss', str(c['ss']), '-t', str(dur), '-i', c['f']]
    ins += ['-loop', '1', '-t', str(dur), '-i', f'{wd}/lab.png', '-loop', '1', '-t', str(dur), '-i', f'{wd}/mask.png']
    fc = f"[{nm + 2}:v]format=gray,split={nm}" + ''.join(f'[mk{k}]' for k in range(nm)) + ';'
    for k, c in enumerate(s['cells']):
        tm = TM + ',' if is_hdr(c['f']) else ''; z = c.get('z', 1.0)
        fc += (f"[{k + 1}:v]{tm}crop=w='min(iw,ih*{cw}/{ch})/{z}':h='min(iw,ih*{cw}/{ch})/{z}*{ch}/{cw}':x='max(0,min(iw-ow,iw*{c.get('cx', .5)}-ow/2))':"
               f"y='max(0,min(ih-oh,ih*{c.get('cy', .5)}-oh/2))',scale={cw}:{ch},fps=30,"
               f"tpad=stop_mode=clone:stop_duration={dur},trim=0:{dur},setpts=PTS-STARTPTS,format=rgba[c{k}];"
               f"[c{k}][mk{k}]alphamerge[m{k}];")
    last = '0:v'
    for k, (px, py) in enumerate(pos[:nm]):
        fc += f"[{last}][m{k}]overlay={px}:{py}[b{k}];"; last = f'b{k}'
    fc += f"[{last}][{nm + 1}:v]overlay=0:0,format=yuv420p[v]"
    run(['ffmpeg', '-nostdin', '-y', '-v', 'error', *ins, '-filter_complex', fc, '-map', '[v]', '-t', str(dur),
         '-c:v', 'libx264', '-crf', '19', '-r', '30', '-movflags', '+faststart', out])
    run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', '2', '-i', out, '-frames:v', '1', '-q:v', '2', out.replace('.mp4', '_cover.jpg')])
    print(out)


if __name__ == '__main__':
    {'reel': reel, 'cover': cover, 'collage': collage}[sys.argv[1]](sys.argv[2], sys.argv[3])
