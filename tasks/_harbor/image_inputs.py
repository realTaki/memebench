"""Participant archive contains executable benchmark source and profiles, not results."""
from pathlib import PurePosixPath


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
