from pathlib import Path
import pymupdf

PDF_PATH = Path("trial.pdf") 
OUT_IMG = Path("components_map.png")
OUT_TXT = Path("components_report.txt")

DPI = 150  # Use 300 if you want higher-res pixel readouts
SCALE = DPI / 72.0

# Optional: if you have ITC Benguiat TTF/OTF locally, set it for exact width measurement
BENGUIAT_FONT_PATH = None  # e.g. r"C:\fonts\ITCBenguiat.ttf"
TARGET_NAME_SIZE = 87.5
MIN_NAME_SIZE = 28.0
SAMPLE_NAME = "Trichipalli Mutuswami Venu Gopal Iyer"  # Test a long name to verify auto-shrink


def pt_to_px_rect(r: fitz.Rect, scale: float) -> tuple[int, int, int, int]:
    return (
        int(round(r.x0 * scale)),
        int(round(r.y0 * scale)),
        int(round(r.x1 * scale)),
        int(round(r.y1 * scale)),
    )


def fit_centered_name_font(
    text: str,
    max_width_pt: float,
    start_size: float = 87.5,
    min_size: float = 28.0,
    fontfile: str | None = None,
) -> tuple[float, float]:
    font = fitz.Font(fontfile=fontfile) if fontfile else fitz.Font("tiro")
    size = start_size
    width = font.text_length(text, fontsize=size)
    while width > max_width_pt and size > min_size:
        size -= 0.5
        width = font.text_length(text, fontsize=size)
    return size, width


doc = fitz.open(PDF_PATH)
page = doc[0]
rect = page.rect
lines: list[str] = []

lines.append(f"File: {PDF_PATH.resolve()}")
lines.append(f"DPI: {DPI} (scale={SCALE:.4f} px/pt)")
lines.append(f"Page (pt): x0={rect.x0:.2f}, y0={rect.y0:.2f}, x1={rect.x1:.2f}, y1={rect.y1:.2f} ({rect.width:.2f} x {rect.height:.2f})")
lines.append(f"Page (px): {int(round(rect.width * SCALE))} x {int(round(rect.height * SCALE))}")

# 1. Embedded Images (QR, portraits, baked crests)
lines.append("\n=== IMAGES ===")
img_candidates: list[tuple[int, fitz.Rect]] = []
for idx, img in enumerate(page.get_images(full=True)):
    xref = img[0]
    for r in page.get_image_rects(xref):
        if r.is_empty or r.is_infinite:
            continue
        px = pt_to_px_rect(r, SCALE)
        w_px, h_px = px[2] - px[0], px[3] - px[1]
        msg = (
            f"IMG[{idx}] xref={xref} | pt=({r.x0:.2f},{r.y0:.2f},{r.x1:.2f},{r.y1:.2f}) "
            f"w={r.width:.2f} h={r.height:.2f} | px={px} w={w_px} h={h_px}"
        )
        lines.append(msg)
        img_candidates.append((idx, r))
        page.draw_rect(r, color=(0.9, 0.1, 0.1), width=1.4)
        page.insert_text((r.x0 + 3, r.y0 + 12), f"IMG {idx}", fontsize=9, color=(0.9, 0.1, 0.1))

# 2. Text Blocks (useful for anchoring Name Y, Date Y, and avoiding collisions)
lines.append("\n=== TEXT BLOCKS ===")
name_anchor_rect: fitz.Rect | None = None
date_anchor_rect: fitz.Rect | None = None

for i, b in enumerate(page.get_text("blocks")):
    x0, y0, x1, y1, text, _, btype = b
    if btype != 0 or not text.strip():
        continue
    r = fitz.Rect(x0, y0, x1, y1)
    px = pt_to_px_rect(r, SCALE)
    clean = " ".join(text.split())
    lines.append(
        f"TXT[{i}] pt=({r.x0:.2f},{r.y0:.2f},{r.x1:.2f},{r.y1:.2f}) | px={px} | {clean!r}"
    )
    page.draw_rect(r, color=(0.1, 0.35, 0.95), width=0.9)
    page.insert_text((r.x0 + 2, max(10.0, r.y0 - 2)), f"T{i}", fontsize=8, color=(0.1, 0.35, 0.95))

    lower = clean.lower()
    if "presented to" in lower:
        name_anchor_rect = r
    if "/" in clean and any(ch.isdigit() for ch in clean):
        date_anchor_rect = r

# 3. Vector Drawings / Borders (summarized)
drawings = page.get_drawings()
lines.append(f"\n=== VECTOR DRAWINGS: {len(drawings)} paths ===")
for i, d in enumerate(drawings[:40]):  # cap text spam on heavy certificates
    r = d["rect"]
    if r.is_empty or r.is_infinite:
        continue
    px = pt_to_px_rect(r, SCALE)
    page.draw_rect(r, color=(0.0, 0.65, 0.45), width=0.5)
    if i < 12:
        lines.append(f"VEC[{i}] pt=({r.x0:.2f},{r.y0:.2f},{r.x1:.2f},{r.y1:.2f}) | px={px}")

# 4. Center guide & candidate Name / QR calculations
cx_pt = rect.width / 2.0
page.draw_line((cx_pt, 0), (cx_pt, rect.height), color=(0.85, 0.6, 0.0), width=1.0, dashes="[4 4]")

# Heuristic horizontal bounds (avoiding right-side portrait/QR if present)
left_limit_pt = rect.x0 + 48.0
right_limit_pt = rect.x1 - 48.0
for _, r in img_candidates:
    # If an image sits in the lower-right quadrant, treat it as a QR candidate
    if r.x0 > rect.width * 0.55 and r.y0 > rect.height * 0.55:
        lines.append(
            f"\nQR CANDIDATE -> pt=({r.x0:.2f},{r.y0:.2f},{r.x1:.2f},{r.y1:.2f}) "
            f"w={r.width:.2f} h={r.height:.2f} | px={pt_to_px_rect(r, SCALE)}"
        )
        page.draw_rect(r, color=(0.65, 0.0, 0.85), width=2.2)

# Candidate Name band (centered between left_limit_pt and right_limit_pt)
max_name_w_pt = right_limit_pt - left_limit_pt
name_y_pt = (name_anchor_rect.y1 + 52.0) if name_anchor_rect else rect.height * 0.48
name_box_pt = fitz.Rect(left_limit_pt, name_y_pt - TARGET_NAME_SIZE * 0.8, right_limit_pt, name_y_pt + 16.0)
page.draw_rect(name_box_pt, color=(0.0, 0.75, 0.1), width=1.5, dashes="[6 3]")

fitted_size, fitted_w = fit_centered_name_font(
    SAMPLE_NAME, max_name_w_pt, TARGET_NAME_SIZE, MIN_NAME_SIZE, BENGUIAT_FONT_PATH
)
centered_x0_pt = ((left_limit_pt + right_limit_pt) - fitted_w) / 2.0

lines.append("\n=== PLACEMENT ESTIMATES ===")
lines.append(f"Center X (pt): {cx_pt:.2f} | (px): {int(round(cx_pt * SCALE))}")
lines.append(f"Name X limits (pt): [{left_limit_pt:.2f}, {right_limit_pt:.2f}] (max_w={max_name_w_pt:.2f} pt)")
lines.append(f"Name Y baseline candidate (pt): {name_y_pt:.2f} | (px): {int(round(name_y_pt * SCALE))}")
lines.append(f"Name box (px): {pt_to_px_rect(name_box_pt, SCALE)}")
lines.append(
    f"Sample {SAMPLE_NAME!r} -> fitted_size={fitted_size:.1f}pt (start={TARGET_NAME_SIZE}pt), "
    f"est_width={fitted_w:.1f}pt, centered_x0_pt={centered_x0_pt:.2f} (px={int(round(centered_x0_pt * SCALE))})"
)
if date_anchor_rect:
    lines.append(
        f"Date block detected (Public Sans 30.2pt ref) -> pt={tuple(round(v, 2) for v in date_anchor_rect)} "
        f"| px={pt_to_px_rect(date_anchor_rect, SCALE)}"
    )

# Render annotated outputs
pix = page.get_pixmap(dpi=DPI, alpha=False)
pix.save(OUT_IMG)
OUT_TXT.write_text("\n".join(lines), encoding="utf-8")

print("\n".join(lines))
print(f"\nSaved image: {OUT_IMG.resolve()}")
print(f"Saved report: {OUT_TXT.resolve()}")
doc.close()
