from collections.abc import Iterable

from app.schemas.resume import EvidenceReference, ValidationIssue


def validate_evidence_ids(
    references: Iterable[EvidenceReference],
    valid_ids: set[str],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for reference in references:
        if reference.source_id not in valid_ids:
            issues.append(
                ValidationIssue(
                    code="unknown_evidence_id",
                    message=(
                        "A review reference uses an identifier absent "
                        "from the candidate."
                    ),
                    source_reference=reference,
                )
            )
    return issues
