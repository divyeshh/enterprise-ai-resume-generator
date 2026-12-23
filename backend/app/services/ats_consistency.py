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
}


def normalize_requirement(value: str) -> str:
    value = value.strip().casefold().strip(".,;:!?").strip()
    value = re.sub(r"[\s_-]+", " ", value)
    return ALIASES.get(value, value)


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

    requirements: list[CanonicalRequirement] = []
    for key, entry in groups.items():
        reported = entry["reported"]
        if key in evidence:
            status = "matched"
            supporting = [evidence[key]]
            explanation = "An explicitly listed candidate skill or technology matches."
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
