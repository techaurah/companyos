"""Artifact file storage.

Departments produce artifacts (drafts, reports, briefs). State holds only
references, so the bytes live here: a plain directory tree rooted at one
base directory. Every path is resolved and checked to stay inside the base
directory, so a crafted artifact id cannot escape with ".." segments.
"""

from __future__ import annotations

from pathlib import Path


class ArtifactStore:
    """Read and write text artifacts under one base directory."""

    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir).expanduser().resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_inside(self, relative: str | Path) -> Path:
        target = (self.base_dir / Path(relative)).resolve()
        if target != self.base_dir and self.base_dir not in target.parents:
            raise ValueError(f"artifact path escapes the store: {relative!r}")
        return target

    def write_text(self, artifact_id: str, text: str) -> str:
        """Write text for an artifact id and return its absolute path."""
        relative = Path(artifact_id)
        if not relative.suffix:
            relative = relative.with_suffix(".txt")
        target = self._resolve_inside(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return str(target)

    def read_text(self, path: str | Path) -> str:
        """Read an artifact by absolute path or path relative to the store."""
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self._resolve_inside(candidate)
        else:
            candidate = candidate.resolve()
            if candidate != self.base_dir and self.base_dir not in candidate.parents:
                raise ValueError(f"artifact path escapes the store: {path!r}")
        return candidate.read_text(encoding="utf-8")

    def list_artifacts(self) -> list[str]:
        """Return store-relative paths of all artifacts, sorted."""
        return sorted(
            str(path.relative_to(self.base_dir))
            for path in self.base_dir.rglob("*")
            if path.is_file()
        )
