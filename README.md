<div align="center">

<img src="assets/watermark.png" alt="Rakhi's Makeover Logo" width="150" />

# Rakhi's Makeover — Certificate Verification

**Official certificate verification portal and registry for Rakhi's Makeover.**

[![Verify Certificate](https://img.shields.io/badge/Verify_Certificate-Live_Portal-c69c53?style=for-the-badge&labelColor=2e2e2e)](https://rohiyaa.github.io/Rakhi-Makeover-Certificate-Verification/)
[![License: All Rights Reserved](https://img.shields.io/badge/License-All_Rights_Reserved-2e2e2e?style=for-the-badge&labelColor=1a1a1a)](LICENSE)

[![Instagram @makeup_by_rakhi3](https://img.shields.io/badge/Instagram-@makeup__by__rakhi3-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/makeup_by_rakhi3/)
[![Instagram @rakhimakeover_salon](https://img.shields.io/badge/Instagram-@rakhimakeover__salon-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/rakhimakeover_salon/)

</div>

---

## About

This repository hosts the official **Rakhi's Makeover** certificate verification portal and student registry used to confirm the authenticity of certificates issued to graduates.

### Sample Certificate

<div align="center">
  <a href="https://rohiyaa.github.io/Rakhi-Makeover-Certificate-Verification/">
    <img src="assets/sample_certificate.jpg" alt="Rakhi's Makeover Sample Certificate Preview" width="820" />
  </a>
  <br />
  <sub><em>Preview only — watermarked sample certificate. Scan the QR code on an issued certificate to verify its record.</em></sub>
</div>

---

## How Verification Works

- **Live Portal:** [rohiyaa.github.io/Rakhi-Makeover-Certificate-Verification](https://rohiyaa.github.io/Rakhi-Makeover-Certificate-Verification/)
- Certificates can be verified via:
  - Query URL: `?id=RM-2026-001`
  - Clean path: `/verify/RM-2026-001`
- Records are served from [`students.json`](students.json) with per-certificate pages under `verify/`.

## Connect With Rakhi's Makeover

| Page | Profile |
| :--- | :--- |
| <img src="https://img.shields.io/badge/Instagram-E4405F?style=flat-square&logo=instagram&logoColor=white" alt="Instagram" /> | [@makeup_by_rakhi3](https://www.instagram.com/makeup_by_rakhi3/) |
| <img src="https://img.shields.io/badge/Instagram-E4405F?style=flat-square&logo=instagram&logoColor=white" alt="Instagram" /> | [@rakhimakeover_salon](https://www.instagram.com/rakhimakeover_salon/) |

---

## Repository Structure

| Path | Description |
| :--- | :--- |
| `index.html`, `404.html`, `verify/` | Static verification portal and per-certificate redirect pages |
| `students.json` | Official registry of issued student certificates |
| `generate.py` | Interactive CLI to generate a branded QR code, render a certificate PDF, append to `students.json`, and create `verify/<ID>/index.html` |
| `add_student.py` | Interactive CLI to add a student record to `students.json` and rebuild `verify/` pages |
| `generate_pages.py` | Rebuilds all static `verify/<ID>/index.html` pages from `students.json` |
| `settings.py` | Central configuration (verification URL prefix, ID prefix, paths, course-to-template mapping) |
| `QR_Generator/` | Branded QR code generator (`rakhi_qr_maker.py`) |
| `templates/` | Course certificate PDF templates |
| `constants/` | Placement/font metadata (`metadata.jsonc`) and coordinate calculation notes |
| `assets/` | Shared brand assets (emblem, favicon, watermark, sample certificate preview) |
| `requirements.txt` | Python dependencies |

## Internal Usage

```bash
pip install -r requirements.txt
```

Generate a certificate, QR code, registry entry, and verification page:

```bash
python generate.py
```

Non-interactive example:

```bash
python generate.py --name "Student Name" --course 1 --duration "1 Year" --date 30-12-2026 --yes
```

Other helpers:

```bash
python add_student.py      # Add a student record without generating a PDF
python generate_pages.py   # Rebuild all verify/<ID>/index.html pages from students.json
```

> **Note:** Configure fonts in `constants/metadata.jsonc` (`ITCBenguiat`, `Public Sans`). If those fonts are not installed locally or placed in `fonts/`, `generate.py` prints a notice and falls back to available serif/sans-serif fonts.

---

## License & Copyright

**All Rights Reserved** — see [`LICENSE`](LICENSE).

This is a brand-specific proprietary repository for **Rakhi's Makeover**. You may not copy, reproduce, modify, redistribute, scrape, or reuse any data, certificate templates, logos, icons, QR designs, images, or visual themes from this repository without prior written permission.
