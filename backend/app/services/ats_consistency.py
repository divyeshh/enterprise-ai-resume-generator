import re
from typing import Any

from app.agents.schemas import (
    ATSAnalysis,
    ATSRequirement,
    CanonicalRequirement,
    ValidatedATSAnalysis,
)

ALIASES = {
    "postgres": "postgresql",
    "amazon web services": "aws",
    "k8s": "kubernetes",
    "js": "javascript",
    "artificial intelligence": "ai",
    "machine learning": "ai ml",
    "ai ml": "ai ml",
    "artificial intelligence machine learning": "ai ml",
}


def normalize_requirement(value: str) -> str:
    value = value.strip().casefold().strip(".,;:!?").strip()
    value = re.sub(r"[\s/_-]+", " ", value)
    return ALIASES.get(value, value)


def build_deterministic_ats(
    profile: dict[str, Any],
    job_description: dict[str, Any],
) -> ATSAnalysis:
    text = str(job_description.get("raw_description", ""))

    def extract_section(label: str) -> list[str]:
        match = re.search(
            rf"{label}\s*:\s*([^.\n]+)",
            text,
            re.I,
        )
        if not match:
            return []
        block = match.group(1)
        block = re.split(r"\bpreferred\s*:?", block, maxsplit=1, flags=re.I)[0]
        parts = re.split(r"\s*(?:,|;|\band\b)\s*", block)
        return [
            part.strip().strip(" .")
            for part in parts
            if len(part.strip().strip(" .")) >= 2
        ]

    required = extract_section("required")
    preferred = extract_section("preferred")
    if not required:
        required = [
            match.strip()
            for match in re.findall(
                r"\b(Python|FastAPI|SQL|Redis|PostgreSQL|Kubernetes|AWS|Docker|PyTorch)\b",
                text,
                re.I,
            )
        ]
    required = list(dict.fromkeys(normalize_requirement(item) for item in required))
    preferred = list(dict.fromkeys(normalize_requirement(item) for item in preferred))
    role = str(job_description.get("title") or "Target role")
    raw = ATSAnalysis(
        target_role=role,
        required_skills=required,
        preferred_skills=preferred,
        keywords=required + preferred,
        responsibilities=[],
        required_experience_years=None,
        seniority_level=None,
        domain_requirements=[],
        education_requirements=[],
        certification_requirements=[],
        matched_requirements=[],
        missing_requirements=[],
        strengths=[],
        tailoring_recommendations=[
            "Emphasize supported requirements using only candidate evidence."
        ],
        alignment_score=0,
        score_explanation="Deterministic fallback assessment.",
    )
    return validate_ats_analysis(raw, profile)


def validate_ats_analysis(
    analysis: ATSAnalysis,
    profile: dict[str, Any],
    *,
    historical: bool = False,
) -> ValidatedATSAnalysis:
    """Derive classifications from explicit skills and the provider's extraction."""
    technical_skills = profile.get("technical_skills")
    evidence: dict[str, str] = {}
    if isinstance(technical_skills, dict):
        for skills in technical_skills.values():
            if isinstance(skills, list):
                for skill in skills:
                    if isinstance(skill, str) and normalize_requirement(skill):
                        evidence.setdefault(
                            normalize_requirement(skill),
                            f"Candidate technical skill: {skill}",
                        )
    for section in ("employment", "projects"):
        entries = profile.get(section)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            technologies = entry.get("technologies")
            if isinstance(technologies, list):
                for skill in technologies:
                    if isinstance(skill, str) and normalize_requirement(skill):
                        evidence.setdefault(
                            normalize_requirement(skill),
                            f"Candidate {section} technology: {skill}",
                        )

    # Preserve complete descriptions; only exact normalized names are merged.
    groups: dict[str, dict[str, Any]] = {}

    def add(name: str, required: bool, classification: str | None = None) -> None:
        key = normalize_requirement(name)
        if not key:
            return
        entry = groups.setdefault(
            key, {"name": name.strip(), "required": required, "reported": set()}
        )
        entry["required"] = entry["required"] or required
        if classification:
            entry["reported"].add(classification)

    for name in analysis.required_skills:
        add(name, True)
    for name in analysis.preferred_skills:
        add(name, False)
    for item in analysis.matched_requirements:
        add(item.requirement, item.required, "matched" if item.matched else "conflict")
    for item in analysis.missing_requirements:
        add(
            item.requirement,
            item.required,
            "missing" if not item.matched else "conflict",
        )

    evidence_text = " ".join(
        [
            str(value).casefold()
            for value in (
                technical_skills or {},
                profile.get("employment", []),
                profile.get("projects", []),
                profile.get("professional_summary", ""),
                profile.get("education", []),
                profile.get("certifications", []),
            )
        ]
    )
    requirements: list[CanonicalRequirement] = []
    for key, entry in groups.items():
        reported = entry["reported"]
        if key in evidence:
            status = "matched"
            supporting = [evidence[key]]
            explanation = "An explicitly listed candidate skill or technology matches."
        elif key in evidence_text and len(key) >= 4:
            status = "partially_matched"
            supporting = []
            explanation = (
                "Related candidate evidence exists, but the exact competency "
                "is not explicitly verified."
            )
        elif reported == {"missing"}:
            status = "missing"
            supporting = []
            explanation = (
                "No matching skill or technology was found "
                "in the candidate's explicit lists."
            )
        else:
            status = "uncertain"
            supporting = []
            explanation = (
                "The classification lacks a verifiable exact match; "
                "review the candidate evidence."
            )
        requirements.append(
            CanonicalRequirement(
                identifier=key,
                requirement=entry["name"],
                normalized_name=key,
                priority="required" if entry["required"] else "preferred",
                status=status,
                evidence=supporting,
                explanation=explanation,
            )
        )

    def coverage(priority: str) -> dict[str, int]:
        items = [item for item in requirements if item.priority == priority]
        return {
            "matched": sum(item.status == "matched" for item in items),
            "partial": sum(item.status == "partially_matched" for item in items),
            "missing": sum(item.status == "missing" for item in items),
            "uncertain": sum(item.status == "uncertain" for item in items),
            "total": len(items),
        }

    required = coverage("required")
    preferred = coverage("preferred")
    required_score = (
        70 * required["matched"] / required["total"] if required["total"] else 0
    )
    preferred_score = (
        30 * preferred["matched"] / preferred["total"] if preferred["total"] else 0
    )
    explanation = (
        f"Required: {required['matched']}/{required['total']} "
        f"× 70 = {required_score:.2f}; "
        f"preferred: {preferred['matched']}/{preferred['total']} "
        f"× 30 = {preferred_score:.2f}. "
        "Missing or uncertain requirements receive no credit; "
        "empty categories contribute zero."
    )
    return ValidatedATSAnalysis(
        **analysis.model_dump(
            exclude={
                "required_skills",
                "preferred_skills",
                "matched_requirements",
                "missing_requirements",
                "alignment_score",
                "score_explanation",
            }
        ),
        required_skills=[
            item.requirement for item in requirements if item.priority == "required"
        ],
        preferred_skills=[
            item.requirement for item in requirements if item.priority == "preferred"
        ],
        matched_requirements=[
            ATSRequirement(
                requirement=item.requirement,
                required=item.priority == "required",
                matched=True,
            )
            for item in requirements
            if item.status == "matched"
        ],
        missing_requirements=[
            ATSRequirement(
                requirement=item.requirement,
                required=item.priority == "required",
                matched=False,
            )
            for item in requirements
            if item.status == "missing"
        ],
        alignment_score=round(required_score + preferred_score, 2),
        score_explanation=explanation,
        requirements=requirements,
        required_coverage=required,
        preferred_coverage=preferred,
        historical_derived=historical,
    )


def add_three_score_assessment(
    analysis: ValidatedATSAnalysis,
    profile: dict[str, Any],
    profile_analysis: dict[str, Any],
    job_description: dict[str, Any],
) -> ValidatedATSAnalysis:
    requirements = analysis.requirements
    required = [item for item in requirements if item.priority == "required"]
    preferred = [item for item in requirements if item.priority == "preferred"]

    def coverage_score(items: list[CanonicalRequirement]) -> float:
        if not items:
            return 0.0
        earned = sum(
            1.0
            if item.status == "matched"
            else 0.5
            if item.status == "partially_matched"
            else 0.0
            for item in items
        )
        return earned / len(items)

    experience_years = float(profile_analysis.get("experience_years", 0) or 0)
    experience_score = min(1.0, experience_years / 5.0)
    project_count = len(profile.get("projects", []))
    project_score = min(1.0, project_count / 2.0)
    level = str(profile_analysis.get("experience_level", "entry")).casefold()
    level_score = {
        "entry": 0.5,
        "mid": 0.75,
        "senior": 1.0,
        "lead": 1.0,
        "executive": 1.0,
    }.get(level, 0.5)
    education = profile.get("education", [])
    education_score = 1.0 if education else 0.5

    categories = {
        "required_technical_skills": {
            "weight": 30,
            "coverage": round(coverage_score(required) * 100, 2),
            "contribution": round(coverage_score(required) * 30, 2),
        },
        "preferred_qualifications": {
            "weight": 10,
            "coverage": round(coverage_score(preferred) * 100, 2),
            "contribution": round(coverage_score(preferred) * 10, 2),
        },
        "professional_experience": {
            "weight": 25,
            "coverage": round(experience_score * 100, 2),
            "contribution": round(experience_score * 25, 2),
        },
        "projects_and_domain": {
            "weight": 15,
            "coverage": round(project_score * 100, 2),
            "contribution": round(project_score * 15, 2),
        },
        "seniority_role_alignment": {
            "weight": 10,
            "coverage": round(level_score * 100, 2),
            "contribution": round(level_score * 10, 2),
        },
        "education_and_qualifications": {
            "weight": 10,
            "coverage": round(education_score * 100, 2),
            "contribution": round(education_score * 10, 2),
        },
    }
    suitability = round(
        sum(float(category["contribution"]) for category in categories.values()), 2
    )

    matched = sum(item.status == "matched" for item in requirements)
    partial = sum(item.status == "partially_matched" for item in requirements)
    missing = sum(item.status == "missing" for item in requirements)
    uncertain = sum(item.status == "uncertain" for item in requirements)
    total = len(requirements)
    optimization_coverage = (matched + 0.5 * partial) / total if total else 0.0
    section_count = sum(
        [
            bool(profile.get("employment")),
            bool(profile.get("technical_skills")),
            bool(profile.get("projects")),
            bool(profile.get("education")),
            bool(profile.get("certifications")),
        ]
    )
    structure_score = section_count / 5
    optimization = round(
        70 * optimization_coverage + 30 * structure_score,
        2,
    )
    quality = round(75 + 25 * structure_score, 2)

    assessment = analysis.model_copy(
        update={
            "candidate_suitability_score": max(0.0, min(100.0, suitability)),
            "resume_optimization_score": max(0.0, min(100.0, optimization)),
            "resume_quality_score": max(0.0, min(100.0, quality)),
            "score_categories": {
                **categories,
                "resume_optimization": {
                    "weight": 100,
                    "coverage": round(optimization, 2),
                    "matched": matched,
                    "partial": partial,
                    "missing": missing,
                    "uncertain": uncertain,
                },
                "resume_quality": {
                    "weight": 100,
                    "coverage": round(quality, 2),
                    "section_count": section_count,
                    "limitations": "Pre-review structural estimate.",
                },
            },
        }
    )
    return assessment
