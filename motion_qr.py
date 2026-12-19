import os
import math
import random
import numpy as np
import cv2
from PIL import Image

from qr_generator import (
    make_qr, detect_qr_area, paste_2d, paste_3d, hex_to_rgb
)


def _scale_points(points, scale):
    return [(int(x * scale), int(y * scale)) for x, y in points]


def _box_to_poly(box, scale):
    x1, y1, x2, y2 = box
    pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
    return _scale_points(pts, scale)


def _make_mask(shape, pts, dilate=0):
    mask = np.zeros(shape, dtype=np.uint8)
    cv2.fillConvexPoly(mask, np.array(pts, dtype=np.int32), 255)
    if dilate > 0:
        k = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (dilate * 2 + 1, dilate * 2 + 1)
        )
        mask = cv2.dilate(mask, k)
    return mask


def _expand_poly(pts, factor=1.04):
    arr = np.array(pts, dtype=np.float32)
    center = arr.mean(axis=0)
    return (center + (arr - center) * factor).astype(np.int32)


def _save_animation(frames_rgb, output_base, fps):
    mp4_path = f"{output_base}.mp4"
    gif_path = f"{output_base}.gif"

    try:
        import imageio.v2 as imageio
        imageio.mimsave(
            mp4_path,
            frames_rgb,
            fps=fps,
            codec="libx264",
            quality=6,
            pixelformat="yuv420p",
            macro_block_size=16,
        )
        if os.path.exists(mp4_path) and os.path.getsize(mp4_path) > 0:
            return mp4_path
    except Exception as e:
        print(f"MP4 yasashda xatolik, GIF ga o'tamiz: {e}")

    # GIF fallback
    first = Image.fromarray(frames_rgb[0]).convert("P", palette=Image.ADAPTIVE, colors=128)
    pil_frames = [first]
    for f in frames_rgb[1:]:
        pil_frames.append(Image.fromarray(f).quantize(palette=first, dither=Image.Dither.NONE))

    pil_frames[0].save(
        gif_path,
        save_all=True,
        append_images=pil_frames[1:],
        duration=int(1000 / fps),
        loop=0,
        optimize=True,
        disposal=2,
    )
    return gif_path


def generate_motion_qr(
    template_path: str,
    link: str,
    color_hex: str,
    output_base: str,
    category: str = "3D",
    fps: int = 12,
    duration: float = 2.5,
    out_size: int = 640,
) -> str:
    """
    Shablon + QR asosida cinemagraph motion animatsiya yasaydi.
    QR barqaror qoladi, atrofida zarralar va glow harakatlanadi.
    Qaytaradi: tayyor .mp4 yoki .gif fayl yo'li.
    """
    os.makedirs("temp", exist_ok=True)
    static_path = f"{output_base}.static.png"

    # 1. QR ni shablonga yopishtirib statik kompozit yasash
    qr_img = make_qr(link, color_hex, "white")

    if category == "2D":
        area = detect_qr_area(template_path, "2D")
        paste_2d(template_path, qr_img, static_path)
        poly_orig = _box_to_poly(area, 1.0)
    else:
        area = detect_qr_area(template_path, "3D")
        paste_3d(template_path, qr_img, static_path)
        poly_orig = [(int(x), int(y)) for x, y in area]

    # 2. Ish o'lchamiga keltirish (tezlik uchun)
    base_img = Image.open(static_path).convert("RGB")
    orig_w, orig_h = base_img.size
    scale = out_size / max(orig_w, orig_h)

    work_w = max(16, int(round(orig_w * scale)))
    work_h = max(16, int(round(orig_h * scale)))
    work_img = base_img.resize((work_w, work_h), Image.LANCZOS)
    base_np = np.array(work_img)

    poly = _scale_points(poly_orig, scale)

    # QR atrofini himoya qilish maskasi (zarralar QR ustiga tushmasin)
    qr_core_mask = _make_mask((work_h, work_w), poly, dilate=2)
    qr_protect_mask = _make_mask((work_h, work_w), poly, dilate=22)
    glow_poly = _expand_poly(poly, factor=1.035)

    # 3. Zarralar (fireflies / uchqunlar)
    seed = sum((i + 1) * ord(c) for i, c in enumerate(link)) & 0xFFFFFFFF
    rng = random.Random(seed)

    accent_rgb = hex_to_rgb(color_hex)
    gold = (255, 220, 130)
    white_soft = (255, 255, 240)
    particles = []
    for _ in range(55):
        px = rng.randint(15, work_w - 15)
        py = rng.randint(15, work_h - 15)
        # QR ichida boshlanmasin
        if qr_protect_mask[py, px] > 0:
            px = rng.choice([rng.randint(10, 60), rng.randint(work_w - 60, work_w - 10)])
        col_choice = rng.choice([gold, gold, white_soft, accent_rgb])
        col_choice = tuple(min(255, c + 70) for c in col_choice)
        particles.append({
            "x": px,
            "y": py,
            "r": rng.randint(2, 5),
            "vx": rng.uniform(-0.7, 0.7),
            "vy": rng.uniform(-0.9, 0.3),
            "phase": rng.uniform(0, math.pi * 2),
            "twinkle": rng.uniform(1.2, 2.8),
            "color": col_choice,
        })

    total_frames = max(8, int(fps * duration))
    frames_rgb = []

    # 4. Kadrlarni yasash
    for f in range(total_frames):
        t = f / total_frames
        angle = 2 * math.pi * t

        # Sekin "nafas olish" zoom (maks 1.2% — QR barqaror qoladi)
        zoom = 1.0 + 0.012 * (0.5 - 0.5 * math.cos(angle))
        if zoom > 1.0005:
            M = cv2.getRotationMatrix2D((work_w / 2, work_h / 2), 0, zoom)
            frame = cv2.warpAffine(
                base_np, M, (work_w, work_h),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REFLECT_101
            )
        else:
            frame = base_np.copy()

        # 4.1 QR atrofida pulslanuvchi glow
        glow_mask = np.zeros((work_h, work_w), dtype=np.uint8)
        cv2.polylines(
            glow_mask, [glow_poly], True, 255,
            thickness=14, lineType=cv2.LINE_AA
        )
        glow_mask = cv2.GaussianBlur(glow_mask, (31, 31), 0)
        # QR ning ichki qismini himoya qilamiz
        glow_mask[qr_core_mask > 0] = 0

        glow_alpha = 0.16 + 0.14 * math.sin(angle)  # 0.02..0.30
        glow_alpha = max(0.0, glow_alpha)
        if glow_alpha > 0:
            glow_color = np.zeros_like(frame)
            gc = tuple(min(255, c + 80) for c in accent_rgb)
            glow_color[:] = gc
            glow_weight = (glow_mask.astype(np.float32) / 255.0) * glow_alpha
            frame = (
                frame.astype(np.float32) * (1.0 - glow_weight[..., None])
                + glow_color.astype(np.float32) * glow_weight[..., None]
            ).clip(0, 255).astype(np.uint8)

        # 4.2 Uchar zarralar / uchqunlar
        p_layer = np.zeros((work_h, work_w, 3), dtype=np.uint8)
        for p in particles:
            px = int((p["x"] + p["vx"] * f * 3.0) % work_w)
            py = int((p["y"] + p["vy"] * f * 3.0) % work_h)
            if qr_protect_mask[py, px] > 0:
                continue

            twinkle = 0.35 + 0.65 * abs(math.sin(angle * p["twinkle"] + p["phase"]))
            col = tuple(int(c * twinkle) for c in p["color"])
            cv2.circle(p_layer, (px, py), p["r"], col, -1, cv2.LINE_AA)

        if p_layer.any():
            p_blur = cv2.GaussianBlur(p_layer, (9, 9), 0)
            # Additiv yorug'lik
            frame = cv2.addWeighted(frame, 1.0, p_blur, 0.85, 0)

        frames_rgb.append(frame)

    # 5. Saqlash
    result_path = _save_animation(frames_rgb, output_base, fps)

    # Statik vaqtinchalik faylni tozalash
    try:
        os.remove(static_path)
    except Exception:
        pass

    return result_path