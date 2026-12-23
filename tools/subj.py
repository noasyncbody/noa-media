"""Subject isolation: darken + blur background behind NOA (rembg u2net_human_seg)."""
import cv2, numpy as np, onnxruntime as ort, os
_S = None
def _sess():
    global _S
    if _S is None:
        o = ort.SessionOptions(); o.intra_op_num_threads = 2
        _S = ort.InferenceSession(os.path.expanduser('~/.u2net/u2net_human_seg.onnx'), o, providers=['CPUExecutionProvider'])
    return _S
def mask(bgr):
    h, w = bgr.shape[:2]
    x = cv2.resize(bgr, (320, 320))[:, :, ::-1].astype(np.float32) / 255.
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    s = _sess(); m = s.run(None, {s.get_inputs()[0].name: x})[0][0, 0]
    m = (m - m.min()) / (m.max() - m.min() + 1e-6)
    return cv2.resize(m, (w, h))
def apply(bgr, m, dark=0.5, blur=0.035, grow=0.012):
    """Sharpness follows a grown mask (thin features like the nose never blur);
    darkening follows the tight mask (no bright halo)."""
    h, w = bgr.shape[:2]
    tight = (m > 0.04).astype(np.uint8)
    d = int(max(h, w) * grow) | 1
    grown = cv2.dilate(tight, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d)))
    kf = int(max(h, w) * 0.01) | 1
    a_sharp = cv2.GaussianBlur(grown.astype(np.float32), (kf, kf), 0)[..., None]
    kt = int(max(h, w) * 0.006) | 1
    a_lit = cv2.GaussianBlur(tight.astype(np.float32), (kt, kt), 0)[..., None]
    sm = cv2.resize(bgr, (w // 4, h // 4)); kb = int(max(h, w) * blur / 4) | 1
    bg = cv2.resize(cv2.GaussianBlur(sm, (kb, kb), 0), (w, h)).astype(np.float32)
    mix = bg * (1 - a_sharp) + bgr.astype(np.float32) * a_sharp
    out = mix * (dark + (1 - dark) * a_lit)
    return np.clip(out, 0, 255).astype(np.uint8)


def video(src, dst, dark=0.45, every=3):
    """Isolate NOA in a rendered 1080x1920 segment: mask every `every` frames, reuse in between."""
    import subprocess
    cap = cv2.VideoCapture(src); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    p = subprocess.Popen(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}',
                          '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium',
                          '-pix_fmt', 'yuv420p', dst], stdin=subprocess.PIPE)
    i = 0; m = None
    while True:
        ok, fr = cap.read()
        if not ok: break
        if i % every == 0: m = mask(fr)
        out = apply(fr, m, dark=dark)
        p.stdin.write(cv2.cvtColor(out, cv2.COLOR_BGR2RGB).tobytes()); i += 1
    p.stdin.close(); p.wait(); cap.release()
