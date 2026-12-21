#!/usr/bin/env python3
"""
Cinema-grade 50fps 2-pass 2D FFT phase-correlation stabilizer for 4K -> 1080x1920 vertical footage.
Uses REAL 4K pixel headroom (1296x2304 -> 1080x1920) — mathematically ZERO mirror/edge artifacts!
"""
import os, subprocess
import numpy as np

def gaussian_smooth_1d(arr, sigma=14.0):
    n = len(arr)
    if n < 5:
        return arr.copy()
    r = int(min(n - 1, max(3, round(sigma * 3))))
    k = np.arange(-r, r + 1, dtype=np.float64)
    w = np.exp(-0.5 * (k / sigma) ** 2)
    w /= w.sum()
    padded = np.pad(arr, (r, r), mode='reflect')
    return np.convolve(padded, w, mode='valid')

def phase_corr_shift(prev_f, curr_f, win):
    f1 = np.fft.rfft2((prev_f - prev_f.mean()) * win)
    f2 = np.fft.rfft2((curr_f - curr_f.mean()) * win)
    R = f1 * np.conj(f2)
    R /= (np.abs(R) + 1e-8)
    corr = np.fft.irfft2(R, s=prev_f.shape)
    h, w = corr.shape
    idx = np.argmax(corr)
    py, px = divmod(idx, w)
    def refine(c_minus, c_0, c_plus):
        denom = (c_minus - 2.0 * c_0 + c_plus)
        if abs(denom) < 1e-8: return 0.0
        return np.clip(0.5 * (c_minus - c_plus) / denom, -0.5, 0.5)
    sy = refine(corr[(py - 1) % h, px], corr[py, px], corr[(py + 1) % h, px])
    sx = refine(corr[py, (px - 1) % w], corr[py, px], corr[py, (px + 1) % w])
    dy = (py + sy) if py <= h // 2 else (py + sy - h)
    dx = (px + sx) if px <= w // 2 else (px + sx - w)
    return float(dx), float(dy)

def stabilize_clip_50fps(src_path, s_in, out_dur, speed, out_clip, is_voice=False, is_selfie=False, smooth_sigma=15.0):
    W_WORK, H_WORK = 1296, 2304
    W_OUT, H_OUT = 1080, 1920
    X_BASE = (W_WORK - W_OUT) // 2  # 108px real headroom left & right
    # POV clips shift down +55px to hide top hair/glasses edge; selfie stays centered!
    Y_BASE = (H_WORK - H_OUT) // 2 if is_selfie else (H_WORK - H_OUT) // 2 + 52
    MAX_DX = 104.0
    MAX_DY = 126.0

    exact_frames = int(round(out_dur * 50))
    exact_dur = exact_frames / 50.0
    src_dur = exact_dur * speed

    # Pass 1: 162x288 grayscale motion analysis at 50fps
    W_A, H_A = 162, 288
    SCALE = W_WORK / W_A
    vf_p1 = f"setpts=PTS/{speed:.5f},fps=50,scale={W_A}:{H_A}:force_original_aspect_ratio=increase:flags=bilinear,crop={W_A}:{H_A}"
    p1 = subprocess.run([
        "ffmpeg", "-v", "error", "-ss", f"{s_in:.3f}", "-t", f"{src_dur + 0.12:.3f}",
        "-i", src_path, "-map", "0:v:0", "-vf", vf_p1, "-frames:v", str(exact_frames),
        "-f", "rawvideo", "-pix_fmt", "gray", "-"
    ], stdout=subprocess.PIPE, check=True)
    frames_g = np.frombuffer(p1.stdout, dtype=np.uint8).reshape((-1, H_A, W_A)).astype(np.float32)
    nf = len(frames_g)

    win = np.outer(np.hanning(H_A), np.hanning(W_A)).astype(np.float32)
    dxs = np.zeros(nf, dtype=np.float64)
    dys = np.zeros(nf, dtype=np.float64)
    for i in range(1, nf):
        dx, dy = phase_corr_shift(frames_g[i - 1], frames_g[i], win)
        if abs(dx) > 16 or abs(dy) > 20:
            dx, dy = 0.0, 0.0
        dxs[i] = dx * SCALE
        dys[i] = dy * SCALE

    path_x = np.cumsum(dxs)
    path_y = np.cumsum(dys)
    sm_x = gaussian_smooth_1d(path_x, sigma=smooth_sigma)
    sm_y = gaussian_smooth_1d(path_y, sigma=smooth_sigma)
    corr_x = MAX_DX * np.tanh((sm_x - path_x) / MAX_DX)
    corr_y = MAX_DY * np.tanh((sm_y - path_y) / MAX_DY)

    # Pass 2: real 4K -> 1296x2304 crop -> 1080x1920 50fps encode (ZERO mirror edges!)
    vf_work = f"setpts=PTS/{speed:.5f},fps=50,scale={W_WORK}:{H_WORK}:force_original_aspect_ratio=increase:flags=lanczos,crop={W_WORK}:{H_WORK}"
    dec = subprocess.Popen([
        "ffmpeg", "-v", "error", "-ss", f"{s_in:.3f}", "-t", f"{src_dur + 0.12:.3f}",
        "-i", src_path, "-map", "0:v:0", "-vf", vf_work, "-frames:v", str(exact_frames),
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
    ], stdout=subprocess.PIPE)

    tmp_v = out_clip + ".v.mp4"
    enc = subprocess.Popen([
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W_OUT}x{H_OUT}", "-r", "50", "-i", "-",
        "-c:v", "h264_videotoolbox", "-b:v", "14M", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", tmp_v
    ], stdin=subprocess.PIPE)

    frame_bytes = W_WORK * H_WORK * 3
    idx = 0
    while True:
        buf = dec.stdout.read(frame_bytes)
        if len(buf) < frame_bytes:
            break
        img = np.frombuffer(buf, dtype=np.uint8).reshape((H_WORK, W_WORK, 3))
        k = min(idx, nf - 1)
        x0 = int(np.clip(round(X_BASE - corr_x[k]), 0, W_WORK - W_OUT))
        y0 = int(np.clip(round(Y_BASE - corr_y[k]), 0, H_WORK - H_OUT))
        crop = img[y0:y0 + H_OUT, x0:x0 + W_OUT, :]
        enc.stdin.write(crop.tobytes())
        idx += 1

    dec.stdout.close(); dec.wait()
    enc.stdin.close(); enc.wait()

    # Audio mux with clarity EQ for real voice / crisp ASMR for action
    atempo = f"atempo={speed:.5f}" if abs(speed - 1.0) > 0.005 else "anull"
    if is_voice:
        af = f"{atempo},highpass=f=110,equalizer=f=2400:t=q:w=1.2:g=3.0,acompressor=threshold=-22dB:ratio=3:attack=8:release=120,volume=1.90,afade=t=in:st=0:d=0.02,afade=t=out:st={max(0.01, exact_dur-0.025):.3f}:d=0.025"
    else:
        af = f"{atempo},highpass=f=180,equalizer=f=5000:t=q:w=1.0:g=2.5,volume=0.72,afade=t=in:st=0:d=0.02,afade=t=out:st={max(0.01, exact_dur-0.025):.3f}:d=0.025"

    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-i", tmp_v,
        "-ss", f"{s_in:.3f}", "-t", f"{src_dur + 0.10:.3f}", "-i", src_path,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-af", af, "-t", f"{exact_dur:.4f}",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        out_clip
    ], check=True)
    os.remove(tmp_v)
    return exact_dur, float(np.std(corr_x)), float(np.std(corr_y))
