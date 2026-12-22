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
def apply(bgr, m, dark=0.5, blur=0.035, feather=0.012):
    h, w = bgr.shape[:2]
    k = int(max(h, w) * feather) | 1
    a = cv2.GaussianBlur(np.clip((m - 0.25) / 0.5, 0, 1), (k, k), 0)
    a = cv2.erode(a, np.ones((3, 3), np.uint8))[..., None]
    sm = cv2.resize(bgr, (w // 4, h // 4)); kb = int(max(h, w) * blur / 4) | 1
    bg = cv2.resize(cv2.GaussianBlur(sm, (kb, kb), 0), (w, h)).astype(np.float32) * dark
    out = bg * (1 - a) + bgr.astype(np.float32) * a
    return np.clip(out, 0, 255).astype(np.uint8)
