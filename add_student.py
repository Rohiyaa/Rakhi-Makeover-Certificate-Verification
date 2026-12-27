"""Interactive CLI helper to add a student to students.json and regenerate verify/ pages.

Usage:
    python add_student.py

Optional flags (any omitted values are prompted interactively):
    python add_student.py --id RM-2026-006 --name "Asha Verma" \
        --course "Bridal Makeup Course" --duration "3 Months" --date 15-01-2027 --yes
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

import generate_pages

ROOT = Path(__file__).resolve().parent
STUDENTS_FILE = ROOT / "students.json"
SEQ_ID_RE = re.compile(r"^RM-(\d{4})-(\d+)$", re.IGNORECASE)


def load_registry() -> tuple[dict | None, list[dict]]:
    if not STUDENTS_FILE.exists():
        return {"students": []}, []
    raw = json.loads(STUDENTS_FILE.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and isinstance(raw.get("students"), list):
        return raw, raw["students"]
    if isinstance(raw, list):
        return None, raw
    raise SystemExit('Invalid students.json format: expected a list or {"students": [...]}.')


def save_registry(wrapper: dict | None, students: list[dict]) -> None:
    payload = wrapper if wrapper is not None else students
    if wrapper is not None:
        wrapper["students"] = students
    tmp_file = STUDENTS_FILE.with_suffix(".json.tmp")
    tmp_file.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tmp_file.replace(STUDENTS_FILE)


def suggest_next_id(students: list[dict]) -> str:
    year = dt.date.today().year
    max_num = 0
    width = 3
    for s in students:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        m = SEQ_ID_RE.match(str(s["id"]).strip())
        if m and int(m.group(1)) == year:
            num_str = m.group(2)
            num = int(num_str)
            if num > max_num:
                max_num = num
                width = max(width, len(num_str))
    return f"RM-{year}-{max_num + 1:0{width}d}"


def normalize_cert_date(raw: str) -> str | None:
    value = raw.strip()
    m_dmy = re.fullmatch(r"(\d{1,2})-(\d{1,2})-(\d{4})", value)
    if m_dmy:
        day, month, year = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        try:
            return dt.date(year, month, day).strftime("%d-%m-%Y")
        except ValueError:
            return None
    m_ymd = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", value)
    if m_ymd:
        year, month, day = int(m_ymd.group(1)), int(m_ymd.group(2)), int(m_ymd.group(3))
        try:
            return dt.date(year, month, day).strftime("%d-%m-%Y")
        except ValueError:
            return None
    return None


def validate_id(cert_id: str, existing_ids: set[str]) -> str | None:
    if not cert_id:
        return "Certificate ID cannot be empty."
    if not generate_pages.VALID_ID_RE.match(cert_id):
        return "Certificate ID may only contain letters, digits, hyphens (-), and underscores (_)."
    if cert_id.lower() in existing_ids:
        return f"Certificate ID '{cert_id}' already exists in students.json."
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


def prompt_id(existing_ids: set[str], suggested: str) -> str:
    while True:
        cert_id = input(f"Certificate ID [{suggested}]: ").strip() or suggested
        err = validate_id(cert_id, existing_ids)
        if not err:
            return cert_id
        print(f"  {err}")


def prompt_date(default_date: str) -> str:
    while True:
        raw = input(f"Certification Date (DD-MM-YYYY) [{default_date}]: ").strip() or default_date
        normalized = normalize_cert_date(raw)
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Add a student to students.json and regenerate static verify/ pages."
    )
    parser.add_argument("--id", dest="cert_id", help="Certificate ID (e.g. RM-2026-006)")
    parser.add_argument("--name", help="Student full name")
    parser.add_argument("--course", help="Course name")
    parser.add_argument("--duration", help="Course duration (e.g. '1 Year' or '15 days')")
    parser.add_argument("--date", dest="cert_date", help="Certification date (DD-MM-YYYY)")
    parser.add_argument("-y", "--yes", action="store_true", help="Skip confirmation prompt")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    wrapper, students = load_registry()
    existing_ids = {
        str(s["id"]).strip().lower()
        for s in students
        if isinstance(s, dict) and s.get("id")
    }
    suggested_id = suggest_next_id(students)
    today_str = dt.date.today().strftime("%d-%m-%Y")

    print("=== Rakhi's Makeover — Add Student ===")

    if args.cert_id is not None:
        cert_id = args.cert_id.strip()
        err = validate_id(cert_id, existing_ids)
        if err:
            print(f"Error: {err}", file=sys.stderr)
            return 1
    else:
        cert_id = prompt_id(existing_ids, suggested_id)

    name = args.name.strip() if args.name is not None else prompt_required("Student Name")
    if not name:
        print("Error: Student Name cannot be empty.", file=sys.stderr)
        return 1

    course_name = args.course.strip() if args.course is not None else prompt_required("Course Name")
    if not course_name:
        print("Error: Course Name cannot be empty.", file=sys.stderr)
        return 1

    duration = (
        args.duration.strip()
        if args.duration is not None
        else prompt_required("Duration", default="1 Year")
    )
    if not duration:
        print("Error: Duration cannot be empty.", file=sys.stderr)
        return 1

    if args.cert_date is not None:
        cert_date = normalize_cert_date(args.cert_date)
        if not cert_date:
            print("Error: Invalid certification date. Use DD-MM-YYYY.", file=sys.stderr)
            return 1
    else:
        cert_date = prompt_date(today_str)

    record = {
        "id": cert_id,
        "name": name,
        "course_name": course_name,
        "duration": duration,
        "certification date": cert_date,
    }

    print("\nNew student record:")
    print(json.dumps(record, indent=2, ensure_ascii=False))

    if not args.yes and not confirm("\nSave to students.json and regenerate verify/ pages?"):
        print("Cancelled. No files were modified.")
        return 0

    students.append(record)
    save_registry(wrapper, students)
    print(f"\nUpdated {STUDENTS_FILE.name}.")

    generate_pages.main()

    print("\nVerification URLs:")
    print(f"  Query URL:  ?id={cert_id}")
    print(f"  Static URL: /verify/{cert_id}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        raise SystemExit(130)
