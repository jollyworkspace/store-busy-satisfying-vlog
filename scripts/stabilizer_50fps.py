#!/usr/bin/env python3
"""
Cinema-grade 50fps 2-pass 2D FFT phase-correlation stabilizer for 4K -> 1080x1920 vertical footage.

Design & Scope:
- Uses REAL 4K pixel headroom: 1296x2304 -> 1080x1920 (horizontal headroom 108px/side,
  vertical headroom 192px/side; POV mode shifts Y_BASE down +52px to crop top glasses/hair
  while keeping MAX_DY=126px within bounds -> mathematically ZERO mirror/edge artifacts).
- Corrects 2D translation (dx, dy) only. Does NOT correct roll/rotation, rolling shutter,
  or optical motion blur.
- Coordinate convention:
    phase_corr_shift(prev_f, curr_f, win) returns (dx, dy, psr) representing the displacement
    of image content from prev_f to curr_f (content moving RIGHT gives dx > 0; DOWN gives dy > 0).
    Therefore, if image content jumps +dx right relative to the smoothed trajectory
    (delta_x = path_x - sm_x > 0), the crop window shifts RIGHT by +corr_x (x0 = X_BASE + corr_x)
    to hold the scene steady.
"""

import argparse
import os
import shutil
import subprocess
import sys
import warnings
import numpy as np

_CACHED_ENCODER = None


def gaussian_smooth_1d(arr, sigma=14.0):
    arr = np.asarray(arr, dtype=np.float64)
    n = len(arr)
    if n < 5 or sigma <= 0:
        return arr.copy()
    r = int(min(n - 1, max(3, round(sigma * 3))))
    k = np.arange(-r, r + 1, dtype=np.float64)
    w = np.exp(-0.5 * (k / sigma) ** 2)
    w /= w.sum()
    padded = np.pad(arr, (r, r), mode="reflect")
    return np.convolve(padded, w, mode="valid")


def phase_corr_shift(prev_f, curr_f, win):
    """
    Estimate sub-pixel 2D translation (dx, dy) of image content from prev_f -> curr_f,
    plus peak-to-sidelobe ratio (PSR) confidence score.

    Positive dx means scene content moved RIGHT in curr_f relative to prev_f.
    Positive dy means scene content moved DOWN in curr_f relative to prev_f.
    """
    f_prev = np.fft.rfft2((prev_f - prev_f.mean()) * win)
    f_curr = np.fft.rfft2((curr_f - curr_f.mean()) * win)
    # R = F_curr * conj(F_prev) => exp(-j 2pi (ky*dy/H + kx*dx/W))
    # irfft2(R) peaks at (+dy, +dx).
    R = f_curr * np.conj(f_prev)
    R /= (np.abs(R) + 1e-8)
    corr = np.fft.irfft2(R, s=prev_f.shape)
    h, w = corr.shape
    idx = int(np.argmax(corr))
    py, px = divmod(idx, w)
    peak = float(corr[py, px])

    # Peak-to-Sidelobe Ratio (masking 5x5 region around peak)
    yy = (np.arange(h)[:, None] - py + h // 2) % h - h // 2
    xx = (np.arange(w)[None, :] - px + w // 2) % w - w // 2
    sidelobe = corr[(np.abs(yy) > 2) | (np.abs(xx) > 2)]
    sl_std = float(np.std(sidelobe))
    psr = (peak - float(np.mean(sidelobe))) / (sl_std + 1e-8)

    def refine(c_minus, c_0, c_plus):
        denom = (c_minus - 2.0 * c_0 + c_plus)
        if abs(denom) < 1e-8:
            return 0.0
        return float(np.clip(0.5 * (c_minus - c_plus) / denom, -0.5, 0.5))

    sy = refine(corr[(py - 1) % h, px], corr[py, px], corr[(py + 1) % h, px])
    sx = refine(corr[py, (px - 1) % w], corr[py, px], corr[py, (px + 1) % w])
    dy = (py + sy) if py <= h // 2 else (py + sy - h)
    dx = (px + sx) if px <= w // 2 else (px + sx - w)
    return float(dx), float(dy), float(psr)


def build_atempo_chain(speed):
    """Build valid FFmpeg atempo filter chain for any positive speed factor."""
    if abs(speed - 1.0) <= 0.005:
        return "anull"
    parts = []
    rem = float(speed)
    while rem > 2.0 + 1e-6:
        parts.append("atempo=2.0")
        rem /= 2.0
    while rem < 0.5 - 1e-6:
        parts.append("atempo=0.5")
        rem /= 0.5
    parts.append(f"atempo={rem:.5f}")
    return ",".join(parts)


def has_audio_stream(src_path):
    res = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=index", "-of", "csv=p=0", src_path,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    return res.returncode == 0 and bool(res.stdout.strip())


def detect_video_encoder(preferred="auto"):
    global _CACHED_ENCODER
    if preferred != "auto":
        return preferred
    if _CACHED_ENCODER is not None:
        return _CACHED_ENCODER
    try:
        res = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if "h264_videotoolbox" in res.stdout and sys.platform == "darwin":
            _CACHED_ENCODER = "h264_videotoolbox"
            return _CACHED_ENCODER
    except Exception:
        pass
    warnings.warn(
        "h264_videotoolbox unavailable; falling back to libx264 software encoding.",
        RuntimeWarning,
    )
    _CACHED_ENCODER = "libx264"
    return _CACHED_ENCODER


def _interpolate_invalid(vals, valid_mask, max_interp_gap=3, max_abs=16.0):
    """Interpolate short outlier spans instead of hard-zeroing; damp sustained invalid spans."""
    out = vals.copy()
    n = len(out)
    i = 1
    while i < n:
        if valid_mask[i]:
            i += 1
            continue
        j = i
        while j < n and not valid_mask[j]:
            j += 1
        gap = j - i
        if gap <= max_interp_gap and i > 0 and j < n and valid_mask[i - 1] and valid_mask[j]:
            v0, v1 = out[i - 1], out[j]
            for k in range(i, j):
                alpha = (k - (i - 1)) / float(gap + 1)
                out[k] = np.clip((1.0 - alpha) * v0 + alpha * v1, -max_abs, max_abs)
        else:
            out[i:j] = 0.0
        i = j
    return out


def compute_stabilization_trajectory(
    frames_g,
    scale_to_work,
    smooth_sigma=15.0,
    max_dx=104.0,
    max_dy=126.0,
    psr_min=4.5,
    dark_luma_thresh=12.0,
    dark_std_thresh=3.0,
):
    """
    Compute per-frame crop offset corrections (corr_x, corr_y) and quality diagnostics.
    Crop coordinates should be applied as:
        x0 = clip(round(X_BASE + corr_x[k]), 0, W_WORK - W_OUT)
        y0 = clip(round(Y_BASE + corr_y[k]), 0, H_WORK - H_OUT)
    """
    nf = len(frames_g)
    h_a, w_a = frames_g.shape[1], frames_g.shape[2]
    win = np.outer(np.hanning(h_a), np.hanning(w_a)).astype(np.float32)

    raw_dx = np.zeros(nf, dtype=np.float64)
    raw_dy = np.zeros(nf, dtype=np.float64)
    valid = np.ones(nf, dtype=bool)
    dark_frames = 0
    low_conf_frames = 0

    for i in range(1, nf):
        f_curr = frames_g[i]
        if float(f_curr.mean()) < dark_luma_thresh or float(f_curr.std()) < dark_std_thresh:
            dark_frames += 1
            valid[i] = False
            continue
        dx, dy, psr = phase_corr_shift(frames_g[i - 1], f_curr, win)
        if psr < psr_min or abs(dx) > 16.0 or abs(dy) > 20.0:
            low_conf_frames += 1
            valid[i] = False
            continue
        raw_dx[i] = dx
        raw_dy[i] = dy

    clean_dx = _interpolate_invalid(raw_dx, valid, max_interp_gap=3, max_abs=16.0)
    clean_dy = _interpolate_invalid(raw_dy, valid, max_interp_gap=3, max_abs=20.0)

    dxs = clean_dx * scale_to_work
    dys = clean_dy * scale_to_work
    path_x = np.cumsum(dxs)
    path_y = np.cumsum(dys)
    sm_x = gaussian_smooth_1d(path_x, sigma=smooth_sigma)
    sm_y = gaussian_smooth_1d(path_y, sigma=smooth_sigma)

    # Positive delta means image content moved right/down vs smooth path => shift crop right/down.
    delta_x = path_x - sm_x
    delta_y = path_y - sm_y
    corr_x = max_dx * np.tanh(delta_x / max_dx)
    corr_y = max_dy * np.tanh(delta_y / max_dy)

    # Freeze correction on sustained dark (hand-cover) tail frames to prevent noise drift
    for i in range(1, nf):
        if float(frames_g[i].mean()) < dark_luma_thresh or float(frames_g[i].std()) < dark_std_thresh:
            corr_x[i] = corr_x[i - 1]
            corr_y[i] = corr_y[i - 1]

    # Residual displacement vs smoothed target path before vs after stabilization
    pre_err = np.hypot(delta_x, delta_y)
    post_err = np.hypot(delta_x - corr_x, delta_y - corr_y)
    edge_hits = np.sum((np.abs(corr_x) >= max_dx * 0.96) | (np.abs(corr_y) >= max_dy * 0.96))

    stats = {
        "frames": int(nf),
        "std_corr_x": float(np.std(corr_x)),
        "std_corr_y": float(np.std(corr_y)),
        "pre_rms_px": float(np.sqrt(np.mean(pre_err ** 2))),
        "post_rms_px": float(np.sqrt(np.mean(post_err ** 2))),
        "pre_max_px": float(np.max(pre_err)) if nf else 0.0,
        "post_max_px": float(np.max(post_err)) if nf else 0.0,
        "edge_hit_rate": float(edge_hits / max(1, nf)),
        "low_conf_rate": float(low_conf_frames / max(1, nf - 1)),
        "dark_frames": int(dark_frames),
    }
    return corr_x, corr_y, stats


def _two_stage_seek_args(s_in):
    """Fast pre-seek + frame-accurate post-seek so video and audio share exact start timestamp."""
    if s_in <= 2.5:
        return [], ["-ss", f"{s_in:.4f}"]
    pre = max(0.0, s_in - 2.0)
    post = s_in - pre
    return ["-ss", f"{pre:.4f}"], ["-ss", f"{post:.4f}"]


def stabilize_clip_50fps(
    src_path,
    s_in,
    out_dur,
    speed,
    out_clip,
    is_voice=False,
    is_selfie=False,
    smooth_sigma=15.0,
    encoder="auto",
    fallback_on_fail=False,
):
    # Parameter validation
    if not src_path or not os.path.isfile(src_path):
        raise FileNotFoundError(f"Source video not found: {src_path}")
    if s_in < 0:
        raise ValueError(f"s_in must be >= 0, got {s_in}")
    if out_dur <= 0:
        raise ValueError(f"out_dur must be > 0, got {out_dur}")
    if not (0.25 <= speed <= 8.0):
        raise ValueError(f"speed must be in [0.25, 8.0], got {speed}")
    if smooth_sigma <= 0:
        raise ValueError(f"smooth_sigma must be > 0, got {smooth_sigma}")

    W_WORK, H_WORK = 1296, 2304
    W_OUT, H_OUT = 1080, 1920
    X_BASE = (W_WORK - W_OUT) // 2  # 108px real horizontal headroom per side
    # Real vertical headroom is (2304 - 1920) / 2 = 192px per side.
    # POV clips shift down +52px to crop top hair/glasses edge while preserving 140px headroom >= MAX_DY (126px).
    Y_BASE = (H_WORK - H_OUT) // 2 if is_selfie else (H_WORK - H_OUT) // 2 + 52
    MAX_DX = 104.0
    MAX_DY = 126.0

    exact_frames = max(1, int(round(out_dur * 50)))
    exact_dur = exact_frames / 50.0
    src_dur = exact_dur * speed
    pre_ss, post_ss = _two_stage_seek_args(s_in)
    enc_name = detect_video_encoder(encoder)

    # Pass 1: 162x288 grayscale motion analysis at 50fps
    W_A, H_A = 162, 288
    SCALE = W_WORK / W_A
    vf_p1 = (
        f"setpts=(PTS-STARTPTS)/{speed:.6f},fps=50,"
        f"scale={W_A}:{H_A}:force_original_aspect_ratio=increase:flags=bilinear,crop={W_A}:{H_A}"
    )
    p1 = subprocess.run(
        [
            "ffmpeg", "-v", "error",
            *pre_ss, "-i", src_path, *post_ss, "-t", f"{src_dur + 0.15:.4f}",
            "-map", "0:v:0", "-vf", vf_p1, "-frames:v", str(exact_frames),
            "-f", "rawvideo", "-pix_fmt", "gray", "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if p1.returncode != 0:
        raise RuntimeError(f"Pass 1 decode failed ({p1.returncode}): {p1.stderr.decode(errors='ignore')}")
    if len(p1.stdout) < W_A * H_A:
        raise RuntimeError(f"Pass 1 decoded 0 frames from {src_path} at s_in={s_in}")

    n_bytes_p1 = (len(p1.stdout) // (W_A * H_A)) * (W_A * H_A)
    frames_g = np.frombuffer(p1.stdout[:n_bytes_p1], dtype=np.uint8).reshape((-1, H_A, W_A)).astype(np.float32)
    nf = len(frames_g)

    corr_x, corr_y, stats = compute_stabilization_trajectory(
        frames_g,
        scale_to_work=SCALE,
        smooth_sigma=smooth_sigma,
        max_dx=MAX_DX,
        max_dy=MAX_DY,
    )

    diag_warnings = []
    if stats["edge_hit_rate"] > 0.15:
        diag_warnings.append(f"high_edge_hit_rate={stats['edge_hit_rate']:.2%}")
    if stats["low_conf_rate"] > 0.25:
        diag_warnings.append(f"high_low_conf_rate={stats['low_conf_rate']:.2%}")
    if stats["post_rms_px"] > stats["pre_rms_px"] + 1e-6:
        diag_warnings.append(
            f"stabilization_degraded(pre={stats['pre_rms_px']:.2f}px,post={stats['post_rms_px']:.2f}px)"
        )
        if fallback_on_fail:
            corr_x = np.zeros_like(corr_x)
            corr_y = np.zeros_like(corr_y)
            diag_warnings.append("fallback_to_zero_correction")
        else:
            raise RuntimeError(
                f"Stabilization quality check failed: {diag_warnings[-1]}"
            )

    # Pass 2: real 4K -> 1296x2304 crop -> 1080x1920 50fps encode (ZERO mirror edges!)
    vf_work = (
        f"setpts=(PTS-STARTPTS)/{speed:.6f},fps=50,"
        f"scale={W_WORK}:{H_WORK}:force_original_aspect_ratio=increase:flags=lanczos,crop={W_WORK}:{H_WORK}"
    )
    os.makedirs(os.path.dirname(os.path.abspath(out_clip)), exist_ok=True)
    tmp_v = out_clip + ".v.mp4"

    if enc_name == "h264_videotoolbox":
        enc_codec_args = ["-c:v", "h264_videotoolbox", "-b:v", "14M"]
    else:
        enc_codec_args = ["-c:v", "libx264", "-preset", "medium", "-crf", "17"]

    dec = None
    enc = None
    try:
        dec = subprocess.Popen(
            [
                "ffmpeg", "-v", "error",
                *pre_ss, "-i", src_path, *post_ss, "-t", f"{src_dur + 0.15:.4f}",
                "-map", "0:v:0", "-vf", vf_work, "-frames:v", str(exact_frames),
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        enc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W_OUT}x{H_OUT}", "-r", "50", "-i", "-",
                *enc_codec_args, "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", tmp_v,
            ],
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        frame_bytes = W_WORK * H_WORK * 3
        idx = 0
        while True:
            buf = dec.stdout.read(frame_bytes)
            if not buf or len(buf) < frame_bytes:
                break
            img = np.frombuffer(buf, dtype=np.uint8).reshape((H_WORK, W_WORK, 3))
            k = min(idx, nf - 1)
            x0 = int(np.clip(round(X_BASE + corr_x[k]), 0, W_WORK - W_OUT))
            y0 = int(np.clip(round(Y_BASE + corr_y[k]), 0, H_WORK - H_OUT))
            crop = img[y0:y0 + H_OUT, x0:x0 + W_OUT, :]
            enc.stdin.write(crop.tobytes())
            idx += 1

        dec.stdout.close()
        enc.stdin.close()
        dec_err = dec.stderr.read().decode(errors="ignore")
        enc_err = enc.stderr.read().decode(errors="ignore")
        dec_rc = dec.wait()
        enc_rc = enc.wait()

        if dec_rc != 0:
            raise RuntimeError(f"Pass 2 decode failed ({dec_rc}): {dec_err}")
        if enc_rc != 0:
            raise RuntimeError(f"Pass 2 encode ({enc_name}) failed ({enc_rc}): {enc_err}")
        if idx == 0 or abs(idx - nf) > 1:
            raise RuntimeError(f"Pass 1/Pass 2 frame mismatch: pass1={nf}, pass2={idx}, expected={exact_frames}")

        actual_dur = idx / 50.0

        # Audio mux with clarity EQ for real voice / natural transient-preserving ASMR for action
        # Final alimiter enforces <= -1.0 dBTP (0.891 linear) with auto-level disabled.
        if has_audio_stream(src_path):
            atempo = build_atempo_chain(speed)
            fade_out_st = max(0.01, actual_dur - 0.025)
            if is_voice:
                af = (
                    f"{atempo},highpass=f=110,equalizer=f=2400:t=q:w=1.2:g=3.0,"
                    f"acompressor=threshold=-22dB:ratio=3:attack=8:release=120,"
                    f"volume=1.90,alimiter=limit=0.891:attack=5:release=50:level=disabled,"
                    f"afade=t=in:st=0:d=0.02,afade=t=out:st={fade_out_st:.3f}:d=0.025"
                )
            else:
                af = (
                    f"{atempo},highpass=f=180,equalizer=f=5000:t=q:w=1.0:g=1.8,"
                    f"volume=0.72,alimiter=limit=0.891:attack=5:release=50:level=disabled,"
                    f"afade=t=in:st=0:d=0.02,afade=t=out:st={fade_out_st:.3f}:d=0.025"
                )
            audio_trim_s = float(post_ss[-1]) if post_ss else 0.0
            af = f"atrim=start={audio_trim_s:.4f},asetpts=PTS-STARTPTS," + af
            mux = subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-i", tmp_v,
                    *pre_ss, "-i", src_path,
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-af", af, "-t", f"{actual_dur:.4f}",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    "-movflags", "+faststart", out_clip,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            if mux.returncode != 0:
                raise RuntimeError(f"Audio mux failed ({mux.returncode}): {mux.stderr.decode(errors='ignore')}")
        else:
            # Generate silent stereo track so downstream concat pipelines stay stream-consistent
            diag_warnings.append("no_source_audio_generated_silence")
            mux = subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-i", tmp_v,
                    "-f", "lavfi", "-t", f"{actual_dur:.4f}", "-i", "anullsrc=r=48000:cl=stereo",
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out_clip,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            if mux.returncode != 0:
                raise RuntimeError(f"Silent audio mux failed ({mux.returncode}): {mux.stderr.decode(errors='ignore')}")

        # Mandatory post-mux verification: guarantee output clip actually contains a valid video stream
        vchk = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height", "-of", "csv=p=0", out_clip,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if vchk.returncode != 0 or not vchk.stdout.strip():
            raise RuntimeError(f"Post-mux verification failed: {out_clip} has no valid video stream!")
    finally:
        for proc in (dec, enc):
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait()
        if os.path.exists(tmp_v):
            os.remove(tmp_v)

    stats.update({
        "exact_dur": actual_dur,
        "expected_frames": exact_frames,
        "actual_frames": idx,
        "encoder": enc_name,
        "warnings": diag_warnings,
    })
    return stats


def run_self_test():
    """Synthetic red/green tests verifying +/-X, +/-Y translation, static, dark freeze, and atempo."""
    rng = np.random.default_rng(2026)
    H_A, W_A = 288, 162
    SCALE = 8.0
    win = np.outer(np.hanning(H_A), np.hanning(W_A)).astype(np.float32)
    base = rng.normal(128.0, 38.0, (H_A, W_A)).astype(np.float32)

    # 1. Sign convention checks for +X, -X, +Y, -Y, static
    cases = [
        ("+X right +8px", (0, 8), (8.0, 0.0)),
        ("-X left  -8px", (0, -8), (-8.0, 0.0)),
        ("+Y down  +6px", (6, 0), (0.0, 6.0)),
        ("-Y up    -6px", (-6, 0), (0.0, -6.0)),
        ("static   0px", (0, 0), (0.0, 0.0)),
    ]
    for label, (sy, sx), (exp_dx, exp_dy) in cases:
        shifted = np.roll(np.roll(base, shift=sy, axis=0), shift=sx, axis=1)
        dx, dy, psr = phase_corr_shift(base, shifted, win)
        assert abs(dx - exp_dx) < 0.15 and abs(dy - exp_dy) < 0.15, (
            f"Sign test failed for {label}: got ({dx:.3f}, {dy:.3f}), expected ({exp_dx}, {exp_dy})"
        )
        assert psr > 10.0, f"PSR unexpectedly low for {label}: {psr:.2f}"

    # 2. End-to-end 32px step-shake stabilization check (synthetic 20-frame clip)
    # Build a 1296x2304 textured canvas, shift content right by +32px at frame 10..19 (camera jerk left)
    n_frames = 20
    shift_work_x = np.array([0.0] * 10 + [32.0] * 10, dtype=np.float64)
    shift_a_x = shift_work_x / SCALE  # +4px in analysis space
    frames = np.stack([np.roll(base, shift=int(round(s)), axis=1) for s in shift_a_x], axis=0)
    corr_x, corr_y, st = compute_stabilization_trajectory(frames, scale_to_work=SCALE, smooth_sigma=6.0)
    # After cropping with x0 = X_BASE + corr_x, residual scene motion vs smooth target = (shift_work_x - sm) - corr_x
    sm_true = gaussian_smooth_1d(shift_work_x, sigma=6.0)
    uncorr_max = float(np.max(np.abs(shift_work_x - sm_true)))
    corr_max = float(np.max(np.abs((shift_work_x - sm_true) - corr_x)))
    wrong_sign_max = float(np.max(np.abs((shift_work_x - sm_true) + corr_x)))
    assert corr_max < 1.0, f"Stabilization residual too large: {corr_max:.3f}px"
    assert corr_max < uncorr_max * 0.1, f"Did not reduce shake: pre={uncorr_max:.2f} post={corr_max:.2f}"

    # 3. Dark hand-cover tail freeze check
    dark_seq = frames.copy()
    dark_seq[-4:] = 4.0  # near-black hand-covered frames
    cx_d, cy_d, st_d = compute_stabilization_trajectory(dark_seq, scale_to_work=SCALE, smooth_sigma=6.0)
    assert st_d["dark_frames"] == 4
    assert np.allclose(cx_d[-4:], cx_d[-5]) and np.allclose(cy_d[-4:], cy_d[-5])

    # 4. atempo chaining check
    assert build_atempo_chain(1.0) == "anull"
    assert build_atempo_chain(1.4) == "atempo=1.40000"
    assert build_atempo_chain(3.0) == "atempo=2.0,atempo=1.50000"
    assert build_atempo_chain(0.25) == "atempo=0.5,atempo=0.50000"

    print(
        f"SELF-TEST PASS: sign tests 5/5 OK | 32px step shake max err: "
        f"uncorr={uncorr_max:.2f}px, corrected={corr_max:.2f}px (wrong-sign would be {wrong_sign_max:.2f}px) | "
        f"dark freeze OK | atempo chain OK"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="4K 2-pass 2D FFT 50fps stabilizer")
    parser.add_argument("--self-test", action="store_true", help="Run synthetic stabilization unit tests")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
    else:
        parser.print_help()
