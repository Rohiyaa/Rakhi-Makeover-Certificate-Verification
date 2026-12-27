from pathlib import Path
import qrcode
from PIL import Image, ImageDraw, ImageFont, ImageOps


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def make_brand_qr(
    verify_url: str,
    cert_id: str,
    emblem_path: str,
    out_path: str = "rakhi_makeover_qr_RM-2026-0716.png",
    box_size: int = 16,
    border: int = 4,
    qr_color_hex: str = "#c69c53",
    bg_color_hex: str = "#161616",          # Charcoal background
    logo_ratio: float = 0.19,
) -> Path:
    qr_rgb = hex_to_rgb(qr_color_hex)
    bg_rgb = hex_to_rgb(bg_color_hex)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=box_size,
        border=border,
    )
    qr.add_data(verify_url)
    qr.make(fit=True)

    qr_img = qr.make_image(
        fill_color=qr_rgb,
        back_color=bg_rgb,
    ).convert("RGBA")

    qr_w, qr_h = qr_img.size

    # Center emblem badge (uses the R emblem asset)
    emblem = Image.open(emblem_path).convert("RGBA")
    badge_size = int(qr_w * logo_ratio)
    emblem = ImageOps.fit(emblem, (badge_size, badge_size), method=Image.Resampling.LANCZOS)

    mask = Image.new("L", (badge_size, badge_size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, badge_size, badge_size), fill=255)

    pad = max(8, badge_size // 10)
    plate_size = badge_size + pad * 2
    plate = Image.new("RGBA", (plate_size, plate_size), (0, 0, 0, 0))
    plate_draw = ImageDraw.Draw(plate)
    plate_draw.ellipse(
        (0, 0, plate_size, plate_size),
        fill=(*bg_rgb, 255),
        outline=(*qr_rgb, 255),
        width=max(3, pad // 3),
    )
    plate.paste(emblem, (pad, pad), mask)
    qr_img.alpha_composite(plate, ((qr_w - plate_size) // 2, (qr_h - plate_size) // 2))

    # Charcoal canvas + centered ID box directly below QR
    frame_pad = max(18, qr_w // 28)
    gap_between = max(16, qr_w // 35)
    box_h = max(104, int(qr_w * 0.14))
    canvas_w = qr_w + frame_pad * 2
    canvas_h = qr_h + frame_pad + gap_between + box_h + frame_pad

    canvas = Image.new("RGBA", (canvas_w, canvas_h), (*bg_rgb, 255))
    canvas.alpha_composite(qr_img, (frame_pad, frame_pad))

    draw = ImageDraw.Draw(canvas)
    box_left = frame_pad
    box_right = canvas_w - frame_pad
    box_top = qr_h + frame_pad + gap_between
    box_bottom = box_top + box_h

    draw.rounded_rectangle(
        (box_left, box_top, box_right, box_bottom),
        radius=14,
        fill=(*bg_rgb, 255),
        outline=(*qr_rgb, 255),
        width=max(3, frame_pad // 6),
    )

    font_size = max(46, int(qr_w * 0.085))
    font = None
    for font_candidate in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "arialbd.ttf",
    ]:
        try:
            font = ImageFont.truetype(font_candidate, size=font_size)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()

    # Auto-fit horizontally while keeping exact vertical centering inside the box
    max_text_w = (box_right - box_left) - 32
    bbox = draw.textbbox((0, 0), cert_id, font=font)
    while (bbox[2] - bbox[0]) > max_text_w and font_size > 18:
        font_size -= 2
        font = ImageFont.truetype(font.path, size=font_size) if getattr(font, "path", None) else font
        bbox = draw.textbbox((0, 0), cert_id, font=font)

    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    text_x = box_left + ((box_right - box_left) - text_w) // 2 - bbox[0]
    text_y = box_top + ((box_bottom - box_top) - text_h) // 2 - bbox[1]

    draw.text((text_x, text_y), cert_id, fill=(*qr_rgb, 255), font=font)

    out = Path(out_path)
    canvas.convert("RGB").save(out, quality=95)
    return out


if __name__ == "__main__":
    output = make_brand_qr(
        verify_url="https://rohiyaa.github.io/Rakhi-Makeover-Certificate-Verification/?id=RM-2026-006",
        cert_id="RM-2026-006",
        emblem_path="r_emblem.png",
        out_path="rakhi_makeover_qr_RM-2026-0716.png",
        qr_color_hex="#c69c53",
        bg_color_hex="#2e2e2e",
    )
    print(f"Saved: {output}")
