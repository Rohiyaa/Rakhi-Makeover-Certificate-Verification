"""Interactive CLI to generate a certificate PDF, QR code, registry entry, and verification page.

Usage:
    python generate.py

Optional flags (any omitted values are prompted interactively):
    python generate.py --name "Asha Verma" --course "Professional Beauty & Makeup Course" \
        --duration "1 Year" --date 30-12-2026 --yes
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

import pymupdf

import add_student
import generate_pages
import settings
from QR_Generator import rakhi_qr_maker as qr_maker

ROOT = Path(__file__).resolve().parent
DEFAULT_TEXT_COLOR = (0x2E / 255.0, 0x2E / 255.0, 0x2E / 255.0)
DEFAULT_NAME_BASELINE_RATIO = 0.184  # (0.684 - 0.316) / 2 from ITC Benguiat metrics in template
MIN_NAME_FONT_SIZE = 24.0
FONT_EXTENSIONS = {".ttf", ".otf", ".ttc"}
UNSAFE_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def resolve_path(path_value: str | Path) -> Path:
    path = Path(path_value)
    return path if path.is_absolute() else ROOT / path


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def resolve_qr_path(raw_path: str, cert_id: str) -> Path:
    path = resolve_path(raw_path)
    if raw_path.endswith(("/", "\\")) or path.is_dir():
        return path / f"{cert_id}.png"
    return path


def strip_jsonc(text: str) -> str:
    """Strip // and /* */ comments and trailing commas outside JSON string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False

    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue

        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1

    cleaned = "".join(out)
    # Remove trailing commas before } or ] (safe outside strings after stripping comments)
    return re.sub(r",(\s*[}\]])", r"\1", cleaned)


def load_metadata(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    data = json.loads(strip_jsonc(raw))
    if not isinstance(data, dict):
        raise SystemExit(f"Invalid metadata format in {path}: expected a JSON object.")
    return data


def hex_to_rgb_float(value: str | None) -> tuple[float, float, float]:
    if not value:
        return DEFAULT_TEXT_COLOR
    hex_str = value.lstrip("#")
    if len(hex_str) != 6:
        return DEFAULT_TEXT_COLOR
    return tuple(int(hex_str[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def iter_font_dirs() -> list[Path]:
    dirs: list[Path] = [
        ROOT / "fonts",
        ROOT / "assets" / "fonts",
    ]
    if sys.platform == "win32":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        dirs.append(Path(windir) / "Fonts")
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            dirs.append(Path(local_app_data) / "Microsoft" / "Windows" / "Fonts")
    elif sys.platform == "darwin":
        dirs.extend([Path("/Library/Fonts"), Path.home() / "Library" / "Fonts"])
    else:
        dirs.extend([Path("/usr/share/fonts"), Path("/usr/local/share/fonts")])
    return [d for d in dirs if d.exists()]


def collect_font_files() -> list[Path]:
    files: list[Path] = []
    for folder in iter_font_dirs():
        try:
            for item in folder.rglob("*"):
                if item.is_file() and item.suffix.lower() in FONT_EXTENSIONS:
                    files.append(item)
        except OSError:
            continue
    return files


def font_preference_score(path: Path, query_token: str) -> tuple[int, int, str]:
    stem_token = normalize_token(path.stem)
    # Exact match wins, then prefix/substring matches; prefer Regular/Book over Bold/Italic.
    if stem_token == query_token:
        match_rank = 0
    elif stem_token.startswith(query_token):
        match_rank = 1
    else:
        match_rank = 2

    style_rank = 0
    lower = path.stem.lower()
    if any(tag in lower for tag in ("bold", "italic", "oblique", "light", "thin", "black", "condensed")):
        style_rank = 2
    elif any(tag in lower for tag in ("regular", "book")):
        style_rank = 0
    else:
        style_rank = 1
    return (match_rank, style_rank, path.name.lower())


def find_font_file(
    font_name: str,
    font_files: list[Path],
    extra_aliases: tuple[str, ...] = (),
) -> Path | None:
    direct = Path(font_name)
    if direct.is_file():
        return direct
    repo_rel = ROOT / font_name
    if repo_rel.is_file():
        return repo_rel

    raw_tokens = [font_name, *extra_aliases]
    tokens = [
        normalize_token(Path(t).stem if Path(t).suffix.lower() in FONT_EXTENSIONS else t)
        for t in raw_tokens
    ]
    tokens = [t for t in dict.fromkeys(tokens) if t]

    for token in tokens:
        matches = [f for f in font_files if token in normalize_token(f.stem)]
        if matches:
            matches.sort(key=lambda p: font_preference_score(p, token))
            return matches[0]
    return None


def resolve_font(
    spec: dict,
    fallback_kind: str,
    font_files: list[Path],
) -> tuple[pymupdf.Font, str | None, str | None, str]:
    """Return (Font object, font_file_path, builtin_font_name, display_label)."""
    requested = str(spec.get("font_file") or spec.get("font") or "").strip()
    if not requested:
        builtin = "tiro" if fallback_kind == "serif" else "helv"
        return pymupdf.Font(builtin), None, builtin, builtin

    aliases: list[str] = []
    req_tok = normalize_token(requested)
    if "benguiat" in req_tok:
        aliases.extend(["ITCBenguiat", "BenguiatProITC", "Benguiat"])
    elif "publicsans" in req_tok:
        aliases.extend(["PublicSans-Regular", "PublicSans"])

    found = find_font_file(requested, font_files, tuple(aliases))
    if found is not None:
        return pymupdf.Font(fontfile=str(found)), str(found), None, found.name

    # Fall back gracefully while informing the user.
    if fallback_kind == "serif":
        fallbacks = ("georgia.ttf", "LiberationSerif-Regular.ttf", "NotoSerif-Regular.ttf", "times.ttf")
        builtin = "tiro"
    else:
        fallbacks = ("NotoSans-Regular.ttf", "LiberationSans-Regular.ttf", "arial.ttf", "DejaVuSans.ttf")
        builtin = "helv"

    for fb_name in fallbacks:
        fb_path = find_font_file(fb_name, font_files)
        if fb_path is not None:
            print(f"  Note: font '{requested}' not installed; using fallback '{fb_path.name}'.")
            return pymupdf.Font(fontfile=str(fb_path)), str(fb_path), None, fb_path.name

    print(f"  Note: font '{requested}' not installed; using built-in PDF font '{builtin}'.")
    return pymupdf.Font(builtin), None, builtin, builtin


def get_scale_px_per_pt(meta: dict) -> float:
    meta_section = meta.get("meta") if isinstance(meta.get("meta"), dict) else {}
    scale = meta_section.get("scale_px_per_pt")
    if isinstance(scale, (int, float)) and scale > 0:
        return float(scale)
    dpi = meta_section.get("dpi", 150)
    return float(dpi) / 72.0


def get_rect_pt(section: dict, scale: float) -> pymupdf.Rect:
    if isinstance(section.get("rect_pt"), dict):
        r = section["rect_pt"]
        return pymupdf.Rect(float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"]))
    if isinstance(section.get("rect_px"), dict):
        r = section["rect_px"]
        return pymupdf.Rect(
            float(r["x1"]) / scale,
            float(r["y1"]) / scale,
            float(r["x2"]) / scale,
            float(r["y2"]) / scale,
        )
    raise SystemExit("Metadata section is missing 'rect_pt' and 'rect_px'.")


def get_center_pt(section: dict, scale: float) -> tuple[float, float]:
    if isinstance(section.get("center_pt"), dict):
        c = section["center_pt"]
        return float(c["x"]), float(c["y"])
    if isinstance(section.get("center_px"), dict):
        c = section["center_px"]
        return float(c["x"]) / scale, float(c["y"]) / scale
    rect = get_rect_pt(section, scale)
    return (rect.x0 + rect.x1) / 2.0, (rect.y0 + rect.y1) / 2.0


def load_registry(students_file: Path) -> tuple[dict | None, list[dict]]:
    if not students_file.exists():
        return {"students": []}, []
    raw = json.loads(students_file.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and isinstance(raw.get("students"), list):
        return raw, raw["students"]
    if isinstance(raw, list):
        return None, raw
    raise SystemExit(f"Invalid {students_file.name} format: expected a list or {{\"students\": [...]}}.")


def save_registry(students_file: Path, wrapper: dict | None, students: list[dict]) -> None:
    payload = wrapper if wrapper is not None else students
    if wrapper is not None:
        wrapper["students"] = students
    tmp_file = students_file.with_suffix(".json.tmp")
    tmp_file.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tmp_file.replace(students_file)


def generate_next_id(students: list[dict], prefix: str) -> str:
    prefix_lower = prefix.lower()
    max_num = 0
    width = 3
    for s in students:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        sid = str(s["id"]).strip()
        if not sid.lower().startswith(prefix_lower):
            continue
        suffix = sid[len(prefix) :]
        if suffix.isdigit():
            num = int(suffix)
            if num > max_num:
                max_num = num
                width = max(width, len(suffix))
    return f"{prefix}{max_num + 1:0{width}d}"


def format_pdf_date(dmy_date: str) -> str:
    return dt.datetime.strptime(dmy_date, "%d-%m-%Y").strftime("%d/%m/%Y")


def sanitize_filename(value: str) -> str:
    cleaned = UNSAFE_FILENAME_RE.sub("", value.strip())
    cleaned = re.sub(r"\s+", "_", cleaned).strip("._")
    return cleaned or "student"


def default_duration_for_course(course_name: str) -> str:
    return "15 days" if "15-day" in course_name.lower() else "1 Year"


def resolve_course_choice(raw_value: str, courses: list[str]) -> str | None:
    value = raw_value.strip()
    if value.isdigit():
        idx = int(value)
        if 1 <= idx <= len(courses):
            return courses[idx - 1]
        return None
    for course in courses:
        if course.lower() == value.lower():
            return course
    return None


def prompt_required(label: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    while True:
        val = input(f"{label}{suffix}: ").strip()
        if not val and default is not None:
            return default
        if val:
            return val
        print(f"  {label} is required.")


def prompt_course(courses: list[str]) -> str:
    print("Select Course:")
    for idx, course in enumerate(courses, start=1):
        print(f"  {idx}. {course}")
    while True:
        choice = input(f"Course [1-{len(courses)}]: ").strip()
        matched = resolve_course_choice(choice, courses)
        if matched:
            return matched
        print(f"  Enter a number between 1 and {len(courses)}, or an exact course name.")


def prompt_date(default_date: str) -> str:
    while True:
        raw = input(f"Certification Date (DD-MM-YYYY) [{default_date}]: ").strip() or default_date
        normalized = add_student.normalize_cert_date(raw)
        if normalized:
            return normalized
        print("  Enter a valid date in DD-MM-YYYY format (for example, 30-12-2026).")


def confirm(prompt: str) -> bool:
    while True:
        ans = input(f"{prompt} [Y/n]: ").strip().lower()
        if ans in {"", "y", "yes"}:
            return True
        if ans in {"n", "no"}:
            return False
        print("  Please enter y or n.")


def build_certificate_pdf(
    template_pdf: Path,
    output_pdf: Path,
    meta: dict,
    name: str,
    cert_date_dmy: str,
    qr_image_path: Path,
) -> None:
    if not template_pdf.is_file():
        raise FileNotFoundError(f"Template PDF not found: {template_pdf}")

    scale = get_scale_px_per_pt(meta)
    name_meta = meta["Name"]
    date_meta = meta["Date"]
    qr_meta = meta["QR"]

    font_files = collect_font_files()
    name_font, name_font_file, name_builtin, _ = resolve_font(name_meta, "serif", font_files)
    date_font, date_font_file, date_builtin, _ = resolve_font(date_meta, "sans", font_files)

    doc = pymupdf.open(str(template_pdf))
    try:
        page = doc[0]

        # 1. Student Name (centered, auto-shrunk to max_width_px if needed)
        name_size = float(name_meta.get("font_size", 87.5))
        if "max_width_pt" in name_meta:
            max_width_pt = float(name_meta["max_width_pt"])
        elif "max_width_px" in name_meta:
            max_width_pt = float(name_meta["max_width_px"]) / scale
        else:
            max_width_pt = page.rect.width - 96.0

        text_width = name_font.text_length(name, fontsize=name_size)
        while text_width > max_width_pt and name_size > MIN_NAME_FONT_SIZE:
            name_size -= 0.5
            text_width = name_font.text_length(name, fontsize=name_size)

        center_x, center_y = get_center_pt(name_meta, scale)
        baseline_ratio = float(name_meta.get("baseline_offset_ratio", DEFAULT_NAME_BASELINE_RATIO))
        name_x = center_x - text_width / 2.0
        name_y = center_y + baseline_ratio * name_size
        name_color = hex_to_rgb_float(name_meta.get("color"))

        if name_font_file:
            page.insert_font(fontname="CertNameFont", fontfile=name_font_file)
            name_font_key = "CertNameFont"
        else:
            name_font_key = name_builtin or "tiro"

        page.insert_text(
            (name_x, name_y),
            name,
            fontname=name_font_key,
            fontsize=name_size,
            color=name_color,
        )

        # 2. Certification Date (left-aligned at rect_pt.x1, vertically centered inside rect_pt)
        date_rect = get_rect_pt(date_meta, scale)
        date_size = float(date_meta.get("font_size", 30.2))
        date_text = format_pdf_date(cert_date_dmy)
        date_y = (
            (date_rect.y0 + date_rect.y1) / 2.0
            + ((date_font.ascender + date_font.descender) / 2.0) * date_size
        )
        date_color = hex_to_rgb_float(date_meta.get("color"))

        if date_font_file:
            page.insert_font(fontname="CertDateFont", fontfile=date_font_file)
            date_font_key = "CertDateFont"
        else:
            date_font_key = date_builtin or "helv"

        page.insert_text(
            (date_rect.x0, date_y),
            date_text,
            fontname=date_font_key,
            fontsize=date_size,
            color=date_color,
        )

        # 3. Branded QR Code (preserve aspect ratio inside QR rect)
        qr_rect = get_rect_pt(qr_meta, scale)
        page.insert_image(qr_rect, filename=str(qr_image_path), keep_proportion=True)

        output_pdf.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(output_pdf), garbage=3, deflate=True)
    finally:
        doc.close()


def generate_student_page(student: dict) -> Path:
    cert_id = str(student["id"]).strip()
    if not generate_pages.VALID_ID_RE.match(cert_id):
        raise SystemExit(f"Unsafe certificate ID for page generation: {cert_id!r}")

    verify_dir = generate_pages.VERIFY_DIR
    verify_dir.mkdir(parents=True, exist_ok=True)

    verify_index = verify_dir / "index.html"
    if not verify_index.exists():
        verify_index.write_text(generate_pages.build_verify_index_html(), encoding="utf-8")

    out_dir = verify_dir / cert_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "index.html"
    out_file.write_text(generate_pages.build_stub_html(student), encoding="utf-8")
    return out_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a certificate PDF with branded QR code, add the student to students.json, "
            "and create verify/<ID>/index.html."
        )
    )
    parser.add_argument(
        "--id",
        dest="cert_id",
        help=f"Optional certificate ID override (default: auto-generated with prefix {settings.id_prefix})",
    )
    parser.add_argument("--name", help="Student full name")
    parser.add_argument("--course", help="Course name or menu number from settings.template_names")
    parser.add_argument("--duration", help="Course duration (e.g. '1 Year' or '15 days')")
    parser.add_argument("--date", dest="cert_date", help="Certification date (DD-MM-YYYY or YYYY-MM-DD)")
    parser.add_argument("-y", "--yes", action="store_true", help="Skip confirmation prompt")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    students_file = resolve_path(settings.students_data)
    metadata_file = resolve_path(settings.metadata)
    emblem_file = resolve_path(settings.emblem_path)
    templates_dir = resolve_path(settings.template_path)
    certificates_dir = resolve_path(settings.certificate_path)
    courses = list(settings.template_names.keys())

    if not courses:
        print("Error: settings.template_names is empty.", file=sys.stderr)
        return 1
    if not metadata_file.is_file():
        print(f"Error: Metadata file not found: {metadata_file}", file=sys.stderr)
        return 1
    if not emblem_file.is_file():
        print(f"Error: Emblem file not found: {emblem_file}", file=sys.stderr)
        return 1

    meta = load_metadata(metadata_file)
    wrapper, students = load_registry(students_file)
    existing_ids = {
        str(s["id"]).strip().lower()
        for s in students
        if isinstance(s, dict) and s.get("id")
    }
    today_str = dt.date.today().strftime("%d-%m-%Y")

    print("=== Rakhi's Makeover — Generate Certificate ===")

    if args.cert_id is not None:
        cert_id = args.cert_id.strip()
        err = add_student.validate_id(cert_id, existing_ids)
        if err:
            print(f"Error: {err}", file=sys.stderr)
            return 1
    else:
        cert_id = generate_next_id(students, settings.id_prefix)
        print(f"Generated Certificate ID: {cert_id}")

    name = args.name.strip() if args.name is not None else prompt_required("Student Name")
    if not name:
        print("Error: Student Name cannot be empty.", file=sys.stderr)
        return 1

    if args.course is not None:
        course_name = resolve_course_choice(args.course, courses)
        if not course_name:
            print(
                f"Error: Unknown course {args.course!r}. Choose one of: " + ", ".join(courses),
                file=sys.stderr,
            )
            return 1
    else:
        course_name = prompt_course(courses)

    default_duration = default_duration_for_course(course_name)
    duration = (
        args.duration.strip()
        if args.duration is not None
        else prompt_required("Duration", default=default_duration)
    )
    if not duration:
        print("Error: Duration cannot be empty.", file=sys.stderr)
        return 1

    if args.cert_date is not None:
        cert_date = add_student.normalize_cert_date(args.cert_date)
        if not cert_date:
            print("Error: Invalid certification date. Use DD-MM-YYYY.", file=sys.stderr)
            return 1
    else:
        cert_date = prompt_date(today_str)

    template_file = templates_dir / settings.template_names[course_name]
    if not template_file.is_file():
        print(f"Error: Template PDF not found: {template_file}", file=sys.stderr)
        return 1

    record = {
        "id": cert_id,
        "name": name,
        "course_name": course_name,
        "duration": duration,
        "certification date": cert_date,
    }
    verify_url = f"{settings.verification_url_prefix}{cert_id}"
    qr_output = resolve_qr_path(settings.qr_save_path, cert_id)
    cert_output = certificates_dir / f"{cert_id}_{sanitize_filename(name)}.pdf"

    print("\nCertificate details:")
    print(json.dumps(record, indent=2, ensure_ascii=False))
    print(f"  Template:    {display_path(template_file)}")
    print(f"  Verify URL:  {verify_url}")
    print(f"  Output PDF:  {display_path(cert_output)}")

    if not args.yes and not confirm("\nGenerate QR & certificate, update students.json, and create verify page?"):
        print("Cancelled. No files were modified.")
        return 0

    # 1. Generate branded QR code
    qr_output.parent.mkdir(parents=True, exist_ok=True)
    qr_maker.make_brand_qr(
        verify_url=verify_url,
        cert_id=cert_id,
        emblem_path=str(emblem_file),
        out_path=str(qr_output),
    )

    # 2. Render certificate PDF using metadata.jsonc placement and fonts
    build_certificate_pdf(
        template_pdf=template_file,
        output_pdf=cert_output,
        meta=meta,
        name=name,
        cert_date_dmy=cert_date,
        qr_image_path=qr_output,
    )

    # 3. Append student record to students.json
    students.append(record)
    save_registry(students_file, wrapper, students)

    # 4. Generate verification page only for this specific student
    verify_page = generate_student_page(record)

    print("\nDone!")
    print(f"  QR Image:     {display_path(qr_output)}")
    print(f"  Certificate:  {display_path(cert_output)}")
    print(f"  Registry:     {display_path(students_file)}")
    print(f"  Verify Page:  {display_path(verify_page)}")
    print(f"  Verify URL:   {verify_url}")
    print(f"  Static URL:   /verify/{cert_id}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        raise SystemExit(130)
