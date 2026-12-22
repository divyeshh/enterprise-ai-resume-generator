from typing import Any


def minimize_profile_for_external_provider(profile: dict[str, Any]) -> dict[str, Any]:
    minimized = dict(profile)
    minimized.pop("contact", None)
    minimized.pop("links", None)
    return minimized
