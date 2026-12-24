import io
import re
import zipfile
from pathlib import PurePosixPath
from typing import Any

from docx import Document
from pypdf import PdfReader

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 30
MAX_TEXT_CHARS = 100_000


class ResumeImportError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


HEADINGS = {
    "summary": (
        "summary",
        "professional summary",
        "professional profile",
        "profile",
    ),
    "employment": (
        "experience",
        "employment",
        "work history",
        "professional experience",
    ),
    "projects": ("projects", "project experience", "selected projects"),
    "education": ("education", "academic", "qualifications"),
    "certifications": ("certifications", "certificates", "licenses"),
    "skills": ("skills", "technical skills", "technologies", "competencies"),
}


def _safe_filename(filename: str | None) -> str:
    if not filename:
        return ""
    name = PurePosixPath(filename.replace("\\", "/")).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)[-200:]


def _validate_archive(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 500:
                raise ResumeImportError(400, "DOCX contains too many archive entries")
            total_uncompressed = 0
            for member in members:
                if member.file_size > 20 * 1024 * 1024:
                    raise ResumeImportError(400, "DOCX archive entry is too large")
                total_uncompressed += member.file_size
                if total_uncompressed > 30 * 1024 * 1024:
                    raise ResumeImportError(
                        400, "DOCX archive expands beyond safety limits"
                    )
            names = {member.filename for member in members}
            if "[Content_Types].xml" not in names:
                raise ResumeImportError(400, "File is not a valid DOCX document")
    except zipfile.BadZipFile as exc:
        raise ResumeImportError(400, "Malformed DOCX document") from exc


def _extract_docx(data: bytes) -> str:
    _validate_archive(data)
    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:
        raise ResumeImportError(400, "Malformed DOCX document") from exc
    lines: list[str] = []
    body = document.element.body
    for child in body.iterchildren():
        local_name = child.tag.rsplit("}", 1)[-1]
        if local_name == "p":
            text = "".join(
                node.text or ""
                for node in child.iter()
                if node.tag.rsplit("}", 1)[-1] in {"t", "tab"}
            ).strip()
            if text:
                lines.append(text)
        elif local_name == "tbl":
            for row in child.iterchildren():
                row_name = row.tag.rsplit("}", 1)[-1]
                if row_name != "tr":
                    continue
                cells: list[str] = []
                for cell in row.iter():
                    if cell.tag.rsplit("}", 1)[-1] in {"t"} and cell.text:
                        cells.append(cell.text.strip())
                if cells:
                    lines.append(" | ".join(dict.fromkeys(cells)))
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                lines.append(" | ".join(dict.fromkeys(cells)))
    text = "\n".join(lines)
    if not text.strip():
        raise ResumeImportError(
            422,
            "DOCX contains no extractable text",
        )
    return text[:MAX_TEXT_CHARS]


def _extract_pdf(data: bytes) -> str:
    if not data.startswith(b"%PDF-"):
        raise ResumeImportError(400, "Invalid PDF file signature")
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ResumeImportError(400, "PDF exceeds the 30-page processing limit")
        lines: list[str] = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text:
                lines.append(page_text)
        text = "\n".join(lines)
    except ResumeImportError:
        raise
    except Exception as exc:
        raise ResumeImportError(400, "Malformed PDF document") from exc
    if not text.strip():
        raise ResumeImportError(
            422,
            "PDF has no extractable text. Scanned PDFs are not supported.",
        )
    return text[:MAX_TEXT_CHARS]


def _heading_type(line: str) -> str | None:
    cleaned = re.sub(r"[^a-z ]", " ", line.casefold()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    education_markers = (
        "education",
        "education and training",
        "academic background",
        "academic qualifications",
    )
    if cleaned in education_markers:
        return "education"
    if cleaned.startswith("education"):
        return "education"
    for section, names in HEADINGS.items():
        if cleaned in names:
            return section
    if cleaned.startswith(("work experience", "employment history", "career history")):
        return "employment"
    if cleaned.startswith(
        ("technical skills", "core skills", "tools and technologies")
    ):
        return "skills"
    if cleaned.startswith(("selected projects", "project experience")):
        return "projects"
    if cleaned.startswith(
        ("professional certifications", "licenses and certifications")
    ):
        return "certifications"
    if cleaned.startswith(("education and training", "academic background")):
        return "education"
    return None


def _split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = "unclassified"
    sections[current] = []
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        heading = _heading_type(line)
        if heading:
            current = heading
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def _month_date(value: str) -> str | None:
    match = re.search(
        r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?"
        r"|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?"
        r"|Dec(?:ember)?)\s+(20\d{2}|19\d{2})\b",
        value,
        re.IGNORECASE,
    )
    if match:
        month = match.group(0).split()[0][:3].casefold()
        year = re.search(r"(20\d{2}|19\d{2})", match.group(0))
        months = {
            "jan": "01",
            "feb": "02",
            "mar": "03",
            "apr": "04",
            "may": "05",
            "jun": "06",
            "jul": "07",
            "aug": "08",
            "sep": "09",
            "oct": "10",
            "nov": "11",
            "dec": "12",
        }
        if year:
            return f"{year.group(1)}-{months[month]}-01"
    match = re.search(r"\b(20\d{2}|19\d{2})-(\d{2})\b", value)
    if match:
        month = int(match.group(2))
        if 1 <= month <= 12:
            return f"{match.group(1)}-{match.group(2)}-01"
    match = re.search(r"\b(20\d{2}|19\d{2})\b", value)
    return f"{match.group(1)}-01-01" if match else None


def _extract_employment(lines: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    entries: list[dict[str, Any]] = []
    warnings: list[str] = []
    index = 0
    while index < len(lines):
        line = re.sub(r"^[-•*\s]+", "", lines[index]).strip()
        if "|" not in line:
            index += 1
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) >= 4:
            left = parts[2]
            right = parts[0]
            location = parts[1]
            date_line = " – ".join(parts[3:])
        else:
            left, right = [part.strip() for part in line.split("|", 1)]
            location = None
            date_line = ""
        responsibilities: list[str] = []
        achievements: list[str] = []
        technologies: list[str] = []
        cursor = index + 1
        while cursor < len(lines):
            candidate = lines[cursor].strip()
            if "|" in candidate and not candidate.casefold().startswith(
                ("responsibilities", "achievements")
            ):
                break
            if re.search(r"\b(19|20)\d{2}\b", candidate):
                date_line = candidate
            elif candidate.casefold().startswith("responsibilities"):
                cursor += 1
                while cursor < len(lines) and re.match(
                    r"^[-•*]", lines[cursor].strip()
                ):
                    responsibilities.append(
                        re.sub(r"^[-•*\s]+", "", lines[cursor]).strip()
                    )
                    cursor += 1
                continue
            elif candidate.casefold().startswith("achievements"):
                cursor += 1
                while cursor < len(lines) and re.match(
                    r"^[-•*]", lines[cursor].strip()
                ):
                    achievements.append(re.sub(r"^[-•*\s]+", "", lines[cursor]).strip())
                    cursor += 1
                continue
            elif candidate.casefold().startswith("technologies"):
                technologies = [
                    item.strip()
                    for item in candidate.split(":", 1)[-1].split(",")
                    if item.strip()
                ]
            cursor += 1
        date_line = date_line.replace("–", "-").replace("—", "-").replace("−", "-")
        start = _month_date(date_line)
        is_current = bool(re.search(r"\bpresent\b", date_line, re.I))
        month_values = re.findall(
            r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|"
            r"Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
            r"Nov(?:ember)?|Dec(?:ember)?)\s+(20\d{2}|19\d{2})",
            date_line,
            re.I,
        )
        end = None
        if not is_current and len(month_values) >= 2:
            end_matches = list(
                re.finditer(
                    r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|"
                    r"Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
                    r"Nov(?:ember)?|Dec(?:ember)?)\s+(20\d{2}|19\d{2})",
                    date_line,
                    re.I,
                )
            )
            if len(end_matches) >= 2:
                end = _month_date(end_matches[-1].group(0))
        if not start:
            warnings.append(
                f"Employment entry '{left}' has an ambiguous or missing start date."
            )
        if not is_current and not end:
            end = start
        if start:
            entries.append(
                {
                    "employer": right,
                    "job_title": left,
                    "location": location,
                    "start_date": start,
                    "end_date": None if is_current else end,
                    "is_current": is_current,
                    "responsibilities": responsibilities,
                    "achievements": achievements,
                    "technologies": technologies,
                }
            )
        else:
            warnings.append(
                "Could not validate employment entry "
                f"'{left} | {right}' as schema data."
            )
        index = cursor
    return entries, warnings


def _extract_skills(lines: list[str]) -> dict[str, list[str]]:
    categories: dict[str, list[str]] = {}
    current = "Technical"
    for line in lines:
        match = re.match(r"^([^:]{1,100}):\s*(.+)$", line)
        if match:
            current = match.group(1).strip()
            values = match.group(2)
        else:
            values = line
        items = [
            item.strip()
            for item in re.split(r",|;", values)
            if item.strip() and not item.strip().casefold().startswith("skills")
        ]
        if items:
            categories.setdefault(current, [])
            for item in items:
                if item not in categories[current]:
                    categories[current].append(item)
    return categories


def _extract_projects(lines: list[str]) -> list[dict[str, Any]]:
    projects: list[dict[str, Any]] = []
    for line in lines:
        if "|" not in line:
            continue
        name, remainder = [part.strip() for part in line.split("|", 1)]
        technologies = re.findall(r"\b[A-Za-z][A-Za-z0-9.+-]*\b", remainder)
        projects.append(
            {
                "name": name,
                "description": remainder,
                "technologies": technologies[:20],
                "responsibilities": [],
                "results": [],
            }
        )
    return projects


def _extract_education(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in lines:
        if "|" not in line:
            continue
        institution, remainder = [part.strip() for part in line.split("|", 1)]
        if not re.search(
            r"\b(university|college|institute|school|academy)\b",
            institution,
            re.I,
        ):
            continue
        year_match = re.search(r"\b(20\d{2}|19\d{2})\b", remainder)
        degree = remainder.split(",", 1)[0].strip()
        entries.append(
            {
                "institution": institution,
                "degree": degree or None,
                "field_of_study": None,
                "start_date": None,
                "end_date": f"{year_match.group(1)}-01-01" if year_match else None,
                "description": None,
            }
        )
    return entries


def _extract_certifications(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in lines:
        if "|" not in line:
            continue
        name, issuer = [part.strip() for part in line.split("|", 1)]
        entries.append(
            {
                "name": name,
                "issuer": issuer,
                "issue_date": None,
                "expiration_date": None,
                "credential_id": None,
                "url": None,
            }
        )
    return entries


def extract_resume_text(data: bytes, filename: str | None) -> tuple[str, str]:
    safe_name = _safe_filename(filename)
    lower = safe_name.casefold()
    if lower.endswith(".pdf"):
        return _extract_pdf(data), "pdf"
    if lower.endswith(".docx"):
        if not data.startswith(b"PK"):
            raise ResumeImportError(400, "Invalid DOCX file signature")
        return _extract_docx(data), "docx"
    raise ResumeImportError(
        415,
        "Unsupported file type. Upload a PDF or DOCX resume.",
    )


def import_resume_document(data: bytes, filename: str | None) -> dict[str, Any]:
    if len(data) > MAX_UPLOAD_BYTES:
        raise ResumeImportError(413, "Resume exceeds the 5 MB upload limit")
    text, source_format = extract_resume_text(data, filename)

    sections = _split_sections(text)
    email_match = re.search(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        text,
        re.IGNORECASE,
    )
    phone_match = re.search(
        r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]\d{4}",
        text,
    )
    location_match = re.search(
        r"(?im)^Location:\s*(.+)$",
        text,
    )
    contact: dict[str, Any] = {
        "full_name": "",
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0) if phone_match else None,
        "location": location_match.group(1).strip() if location_match else None,
        "links": [],
    }
    unclassified = sections.get("unclassified", [])
    title_candidates: list[str] = []
    if unclassified:
        first = unclassified[0]
        if 2 <= len(first) <= 200 and "|" not in first:
            contact["full_name"] = first
        for line in unclassified[:12]:
            cleaned = re.sub(
                r"^(title|headline|role)\s*:\s*", "", line, flags=re.I
            ).strip()
            if (
                2 <= len(cleaned) <= 200
                and "|" not in cleaned
                and not re.search(r"@|https?://|\b\d{3}\b", cleaned)
                and cleaned != contact["full_name"]
            ):
                title_candidates.append(cleaned)
    for url in re.findall(r"https?://[^\s]+", text):
        label = "LinkedIn" if "linkedin" in url.casefold() else "Portfolio"
        contact["links"].append({"label": label, "url": url.rstrip(".,;)")})

    employment, warnings = _extract_employment(sections.get("employment", []))
    skills = _extract_skills(sections.get("skills", []))
    if not skills:
        technology_items: list[str] = []
        for entry in employment:
            for item in entry.get("technologies", []):
                if item not in technology_items:
                    technology_items.append(item)
        if technology_items:
            skills = {"Technical": technology_items}
    projects = _extract_projects(sections.get("projects", []))
    education = _extract_education(sections.get("education", []))
    certifications = _extract_certifications(sections.get("certifications", []))
    summary_lines = sections.get("summary", [])
    summary = " ".join(summary_lines[:8]).strip() or None
    target_role = ""
    if title_candidates:
        target_role = title_candidates[0]

    profile = {
        "contact": contact,
        "professional_summary": summary,
        "technical_skills": skills,
        "employment": employment,
        "education": education,
        "projects": projects,
        "certifications": certifications,
        "achievements": [],
        "languages": [],
        "career_preferences": {
            "target_role": target_role,
            "preferred_locations": [],
            "employment_types": [],
            "work_preferences": [],
        },
    }
    if not contact["full_name"]:
        warnings.append("Full name was not identified; review it before saving.")
    if not contact["email"]:
        warnings.append("Email was not identified; review it before saving.")
    if not employment:
        warnings.append("Employment history was not confidently identified.")
    if not summary:
        warnings.append("Professional summary was not identified.")

    return {
        "title": "Imported Resume",
        "source_format": source_format,
        "profile": profile,
        "warnings": warnings,
        "unclassified_text": "\n".join(sections.get("unclassified", []))[:20_000],
        "review_required": True,
        "persisted": False,
    }
