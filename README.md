# Rakhi's Makeover — Certificate Verification

Official certificate verification repository for **Rakhi's Makeover**.

This repository hosts the certificate verification portal and registry used to verify the authenticity of certificates issued by Rakhi's Makeover.

## Verification Portal

- **Live Portal:** https://rohiyaa.github.io/Rakhi-Makeover-Certificate-Verification/
- Certificates can be verified via query link (`?id=RM-2026-001`) or static path (`/verify/RM-2026-001`), backed by [students.json](students.json) and generated pages under `verify/`.

## Instagram

- https://www.instagram.com/makeup_by_rakhi3/
- https://www.instagram.com/rakhimakeover_salon/

## Repository Structure

- `index.html`, `404.html`, `verify/` — Static verification portal and per-certificate redirect pages
- `students.json` — Official registry of issued student certificates
- `generate.py` — Interactive CLI to generate a branded QR code, render the certificate PDF, append to `students.json`, and generate that student's `verify/<ID>/index.html` page
- `add_student.py` — Interactive CLI to add a student record to `students.json` and regenerate `verify/` pages
- `generate_pages.py` — Regenerates static `verify/<ID>/index.html` pages from `students.json`
- `settings.py` — Central configuration (verification URL prefix, ID prefix, paths, course-to-template mapping)
- `QR_Generator/` — Branded QR code generator (`rakhi_qr_maker.py`)
- `templates/` — Course certificate PDF templates
- `constants/` — Placement/font metadata (`metadata.jsonc`) and coordinate calculation notes
- `assets/` — Shared brand assets (emblem, favicon, watermark)
- `requirements.txt` — Python dependencies

## Usage

Install dependencies:

```bash
pip install -r requirements.txt
```

Generate a certificate, QR code, registry entry, and verification page:

```bash
python generate.py
```

Optional non-interactive flags:

```bash
python generate.py --name "Student Name" --course 1 --duration "1 Year" --date 30-12-2026 --yes
```

Other helpers:

```bash
python add_student.py      # Add student record without generating a PDF
python generate_pages.py   # Rebuild all verify/<ID>/index.html pages from students.json
```

> **Note:** Configure the fonts in `constants/metadata.jsonc` (`ITCBenguiat`, `Public Sans`). If those fonts are not installed locally or placed in `fonts/`, `generate.py` prints a notice and falls back to available serif/sans-serif fonts.
