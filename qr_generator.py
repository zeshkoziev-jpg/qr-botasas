import qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image
import cv2
import numpy as np

TEMPLATES = {
    "elven_treetop": {
        "name": "Elven Treetop Tavern",
        "category": "3D",
        "file": "templates/elven_treetop.png",
        "color": "#2F4A26",
    },
    "botanical_maze": {
        "name": "Botanical Stone Maze",
        "category": "3D",
        "file": "templates/botanical_maze.png",
        "color": "#5A4A3A",
    },
    "flower_castle": {
        "name": "Flower Castle Diorama",
        "category": "3D",
        "file": "templates/flower_castle.png",
        "color": "#7A2A4A",
    },
    "celestial_map": {
        "name": "Celestial Map",
        "category": "2D",
        "file": "templates/celestial_map.png",
        "color": "#122A5E",
    },
    "clocks_city": {
        "name": "Clocks and Cityscapes",
        "category": "2D",
        "file": "templates/clocks_city.png",
        "color": "#6B4A1F",
    },
    "desert_town": {
        "name": "Desert Town Street",
        "category": "2D",
        "file": "templates/desert_town.png",
        "color": "#8A5A2A",
    },
}


def hex_to_rgb(hex_color: str):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


def make_qr(data: str, color_hex: str, bg: str = "white") -> Image.Image:
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_H,
        box_size=15,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)

    color_rgb = hex_to_rgb(color_hex)

    if bg == "transparent":
        img = qr.make_image(fill_color=color_rgb, back_color=(255, 255, 255, 0)).convert("RGBA")
    elif bg == "black":
        img = qr.make_image(fill_color=color_rgb, back_color=(0, 0, 0)).convert("RGBA")
    else:
        img = qr.make_image(fill_color=color_rgb, back_color=(255, 255, 255)).convert("RGBA")

    return img


def detect_qr_area(template_path: str, category: str):
    img = cv2.imread(template_path, cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Shablon topilmadi: {template_path}")

    h_img, w_img = img.shape[:2]

    white_mask = cv2.inRange(img, (230, 230, 230), (255, 255, 255))

    kernel = np.ones((15, 15), np.uint8)
    white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_CLOSE, kernel)
    white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_OPEN, kernel)

    contours, _ = cv2.findContours(white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise ValueError(f"Oq joy topilmadi: {template_path}")

    min_area = (w_img * h_img) * 0.02
    valid = [c for c in contours if cv2.contourArea(c) > min_area]
    if not valid:
        valid = contours

    cx_img, cy_img = w_img / 2, h_img / 2

    def score(c):
        area = cv2.contourArea(c)
        x, y, w, h = cv2.boundingRect(c)
        cx, cy = x + w / 2, y + h / 2
        dist = ((cx - cx_img) ** 2 + (cy - cy_img) ** 2) ** 0.5
        return area - dist * 1000

    cnt = max(valid, key=score)

    if category == "2D":
        x, y, w, h = cv2.boundingRect(cnt)
        return (x, y, x + w, y + h)

    peri = cv2.arcLength(cnt, True)
    approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)

    if len(approx) == 4:
        pts = [(int(p[0][0]), int(p[0][1])) for p in approx]
    else:
        box = cv2.boxPoints(cv2.minAreaRect(cnt))
        pts = [(int(p[0]), int(p[1])) for p in box]

    top = min(pts, key=lambda p: p[1])
    bottom = max(pts, key=lambda p: p[1])
    left = min(pts, key=lambda p: p[0])
    right = max(pts, key=lambda p: p[0])

    return [top, right, bottom, left]


def paste_2d(template_path: str, qr_img: Image.Image, output_path: str, box=None, margin_pct: float = 0.05) -> str:
    if box is None:
        box = detect_qr_area(template_path, "2D")

    template = Image.open(template_path).convert("RGBA")
    x1, y1, x2, y2 = box
    box_w = x2 - x1
    box_h = y2 - y1

    margin = int(min(box_w, box_h) * margin_pct)
    qr_size = min(box_w - 2 * margin, box_h - 2 * margin)
    qr_size = max(qr_size, 50)

    qr_resized = qr_img.resize((qr_size, qr_size), Image.LANCZOS)

    paste_x = x1 + (box_w - qr_size) // 2
    paste_y = y1 + (box_h - qr_size) // 2

    template.paste(qr_resized, (paste_x, paste_y), qr_resized)
    template.save(output_path, "PNG")
    return output_path


def paste_3d(template_path: str, qr_img: Image.Image, output_path: str, corners=None, inset: float = 0.90) -> str:
    if corners is None:
        corners = detect_qr_area(template_path, "3D")

    template = Image.open(template_path).convert("RGBA")
    tpl_np = np.array(template)

    qr_np = np.array(qr_img.convert("RGBA"))
    qr_h, qr_w = qr_np.shape[:2]

    src = np.float32([
        [0, 0],
        [qr_w, 0],
        [qr_w, qr_h],
        [0, qr_h],
    ])

    pts = np.array(corners, dtype=np.float32)
    center = pts.mean(axis=0)
    pts = center + (pts - center) * inset

    dst = np.float32([
        pts[0],
        pts[1],
        pts[2],
        pts[3],
    ])

    M = cv2.getPerspectiveTransform(src, dst)

    warped = cv2.warpPerspective(
        qr_np, M,
        (tpl_np.shape[1], tpl_np.shape[0]),
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )

    result = tpl_np.copy()
    mask = warped[:, :, 3] > 0
    result[mask] = warped[mask]

    Image.fromarray(result, "RGBA").save(output_path, "PNG")
    return output_path