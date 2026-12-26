"""Participant archive contains executable benchmark source and profiles, not results."""
from pathlib import PurePosixPath
import re


def participant_sources(paths):
    def included(name):
        if not name.startswith("benchmarks/"):
            return True  # task sources and schemas selected by the caller
        path = PurePosixPath(name)
        parts = path.parts
        # Configurations have one profile and executable source at their root
        # or in their agent/ directory. Result subdirectories are not source.
        if len(parts) == 4:
            return path.name == "config.json" or path.suffix in (".py", ".mjs", ".sh")
        return len(parts) == 5 and parts[3] == "agent" and path.suffix in (".py", ".mjs", ".sh")
    return [name for name in paths if included(name)]


SOURCE_LABEL = "org.memebench.source-sha256"
SOURCE_FIELD = '{{index .Config.Labels "' + SOURCE_LABEL + '"}}'


def native_agent_image_ref(legacy_ref, fingerprint, *, prior=None, reviewed=False):
    """Bind fresh native descriptors to their participant source, not a moving tag.

    Explicit/legacy recoveries keep their previously established image route.
    New source-addressed ordinary recoveries must retain their prior exact ref,
    fingerprint and image ID; a changed participant needs separate review.
    """
    if reviewed or (prior is not None and "agent_image_ref" not in prior):
        return legacy_ref
    if not re.fullmatch(r"memebench-agent:(simple|pi|codex)", legacy_ref):
        raise ValueError("Expected a canonical native Agent image")
    if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise ValueError("Expected a complete participant source fingerprint")
    ref = legacy_ref + "-" + fingerprint
    if prior is not None and not (
        prior.get("agent_image_ref") == ref and
        prior.get("agent_source_sha256") == fingerprint and
        re.fullmatch(r"sha256:[a-f0-9]{64}", prior.get("agent_image_id") or "")
    ):
        raise ValueError("Source-addressed continuation differs from its prior participant")
    return ref


def ensure_source_agent_image(ref, legacy_ref, fingerprint, *, meta, build, tag, required_id=None):
    """Create/reuse only the exact source tag; never replace a legacy/peer tag."""
    if ref != native_agent_image_ref(legacy_ref, fingerprint):
        raise ValueError("Expected an exact source-addressed native Agent image")
    image_id = meta(ref, "{{.Id}}")
    if not image_id:
        if required_id is not None:
            raise ValueError("Source-addressed continuation requires the retained image")
        legacy_id = meta(legacy_ref, "{{.Id}}")
        if legacy_id and meta(legacy_id, SOURCE_FIELD) == fingerprint:
            tag(legacy_id, ref)
            image_id = meta(ref, "{{.Id}}")
            if image_id != legacy_id:
                raise ValueError("Source-addressed Agent alias differs from the qualified image")
        else:
            build(["docker", "build", "--label", f"{SOURCE_LABEL}={fingerprint}", "-t", ref])
            image_id = meta(ref, "{{.Id}}")
    if (not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id) or
        meta(image_id, SOURCE_FIELD) != fingerprint or
        (required_id is not None and image_id != required_id)):
        raise ValueError("Source-addressed Agent image identity mismatch")
    return image_id


def verify_source_agent_resources(profile, expected_id):
    """Every observed native trial must have used the recorded participant."""
    trials = list(profile.get("trials", {}).values()) if "trials" in profile else [profile.get("services", {})]
    if not trials or any(t.get("main", {}).get("image_id") != expected_id for t in trials):
        raise ValueError("Observed native Agent image differs from the bound participant")
