"""Generate static per-certificate pages under verify/ from students.json.

Each student in students.json gets a lightweight verify/<ID>/index.html file so
that clean URLs like https://<domain>/verify/<ID> return HTTP 200 (via GitHub
Pages' static directory index) without cluttering the repository root.

Run after adding or updating students in students.json:
    python generate_pages.py
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STUDENTS_FILE = ROOT / "students.json"
VERIFY_DIR = ROOT / "verify"
VALID_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def get_cert_date_raw(student: dict) -> str:
    value = student.get("certification date") or student.get("certification_date") or ""
    return str(value).strip()


def format_cert_date(raw: str) -> str:
    if not raw:
        return ""
    m_dmy = re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", raw)
    if m_dmy:
        day, month, year = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        try:
            return dt.date(year, month, day).strftime("%d %b %Y")
        except ValueError:
            return raw
    m_ymd = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", raw)
    if m_ymd:
        year, month, day = int(m_ymd.group(1)), int(m_ymd.group(2)), int(m_ymd.group(3))
        try:
            return dt.date(year, month, day).strftime("%d %b %Y")
        except ValueError:
            return raw
    return raw


def build_verify_index_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="theme-color" content="#0e0d0b" />
  <title>Certificate Verification — Rakhi's Makeover</title>
  <meta http-equiv="refresh" content="0; url=../" />
  <style>
    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: #0e0d0b;
      color: #faf6ec;
      font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
      text-align: center;
      padding: 24px;
    }
    a { color: #e0c377; }
  </style>
</head>
<body>
  <p>Opening verification portal… <a href="../">Continue</a></p>
  <script>
    (function () {
      var baseDir = window.location.pathname.replace(/\\/verify\\/?$/i, "/");
      if (!baseDir.endsWith("/")) baseDir += "/";
      window.location.replace(new URL(baseDir, window.location.origin).href);
    })();
  </script>
</body>
</html>
"""


def build_stub_html(student: dict) -> str:
    cert_id = str(student["id"]).strip()
    name = str(student.get("name") or "Student").strip()
    course = str(student.get("course_name") or "Certificate Record").strip()
    cert_date_fmt = format_cert_date(get_cert_date_raw(student))

    title = html.escape(f"{name} ({cert_id}) — Rakhi's Makeover", quote=True)
    desc_parts = [f"{name} — {course}"]
    if cert_date_fmt:
        desc_parts.append(f"Certification Date: {cert_date_fmt}")
    desc = html.escape(
        ". ".join(desc_parts) + ". Official registry record at Rakhi's Makeover.",
        quote=True,
    )
    cert_js = json.dumps(cert_id)
    cert_attr = html.escape(cert_id, quote=True)
    folder_name = VERIFY_DIR.name
    path_pattern_js = json.dumps(rf"/{re.escape(folder_name)}/{re.escape(cert_id)}/?$")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="theme-color" content="#0e0d0b" />
  <title>{title}</title>
  <meta name="description" content="{desc}" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:type" content="website" />
  <meta http-equiv="refresh" content="0; url=../../?id={cert_attr}" />
  <style>
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: #0e0d0b;
      color: #faf6ec;
      font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
      text-align: center;
      padding: 24px;
    }}
    a {{ color: #e0c377; }}
  </style>
</head>
<body>
  <p>Opening certificate <strong>{html.escape(cert_id)}</strong>… <a href="../../?id={cert_attr}">Continue</a></p>
  <script>
    (function () {{
      var certId = {cert_js};
      var cleanPath = window.location.pathname.replace(/\\/+$/, "") || "/";
      var baseDir = window.location.pathname.replace(new RegExp({path_pattern_js}, "i"), "/");
      if (!baseDir.endsWith("/")) baseDir += "/";
      try {{
        sessionStorage.setItem("rm_redirect_path", cleanPath);
      }} catch (_) {{}}
      var target = new URL(baseDir, window.location.origin);
      target.searchParams.set("id", certId);
      window.location.replace(target.href);
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    raw = json.loads(STUDENTS_FILE.read_text(encoding="utf-8"))
    students = raw if isinstance(raw, list) else raw.get("students", [])
    if not isinstance(students, list):
        raise SystemExit('Invalid students.json format: expected a list or {"students": [...]}.')

    VERIFY_DIR.mkdir(parents=True, exist_ok=True)
    (VERIFY_DIR / "index.html").write_text(build_verify_index_html(), encoding="utf-8")

    generated: list[str] = []
    for student in students:
        if not isinstance(student, dict) or not student.get("id"):
            continue
        cert_id = str(student["id"]).strip()
        if not VALID_ID_RE.match(cert_id):
            raise SystemExit(f"Skipping unsafe certificate ID: {cert_id!r}")
        out_dir = VERIFY_DIR / cert_id
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(build_stub_html(student), encoding="utf-8")
        generated.append(cert_id)

    print(
        f"Generated {len(generated)} static certificate page(s) in {VERIFY_DIR.name}/: "
        + ", ".join(generated)
    )


if __name__ == "__main__":
    main()
