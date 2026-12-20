from collections.abc import Iterable


def keyword_alignment(
    required: Iterable[str],
    preferred: Iterable[str],
    matched: Iterable[str],
) -> tuple[float, str]:
    required_list = [item.lower().strip() for item in required if item.strip()]
    preferred_list = [item.lower().strip() for item in preferred if item.strip()]
    matched_set = {item.lower().strip() for item in matched if item.strip()}

    if not required_list and not preferred_list:
        return 0.0, "No extractable job requirements were supplied."

    required_match = sum(
        1 for requirement in required_list if requirement in matched_set
    )
    preferred_match = sum(
        1 for requirement in preferred_list if requirement in matched_set
    )
    required_score = (required_match / len(required_list)) * 70 if required_list else 0
    preferred_score = (
        (preferred_match / len(preferred_list)) * 30 if preferred_list else 0
    )
    total = round(required_score + preferred_score, 2)
    return total, (
        f"Weighted score: required {required_score:.2f}/70 + "
        f"preferred {preferred_score:.2f}/30."
    )
