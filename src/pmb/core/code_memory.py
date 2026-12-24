"""Versioned, structured source-knowledge records (no model or storage calls).

This codec is deliberately independent of an engine instance. It must not
be routed through generic semantic fact deduplication.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import PurePosixPath


def _digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SourceKnowledge:
    project_id: str
    revision: str
    path: str
    kind: str
    symbol: str
    block_key: str
    source_sha256: str
    line_start: int
    line_end: int
    purpose: str
    pseudocode: str
    parent_id: str | None = None
    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    preconditions: tuple[str, ...] = ()
    effects: tuple[str, ...] = ()
    child_ids: tuple[str, ...] = ()
    relations: tuple[tuple[str, str, str], ...] = ()
    unknowns: tuple[str, ...] = ()
    status: str = "OBSERVED"
    extractor_version: str = "unknown"
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        for name in ("project_id", "revision", "path", "kind", "symbol",
                     "block_key", "source_sha256", "purpose",
                     "pseudocode", "extractor_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name}: nonempty text required")
        path = PurePosixPath(self.path)
        if (path.is_absolute() or ".." in path.parts
                or "\\" in self.path or ":" in self.path
                or str(path) != self.path):
            raise ValueError("path must be normalized and project-relative")
        if self.kind not in {"ROOT", "FOLDER", "FILE", "SYMBOL", "BLOCK"}:
            raise ValueError("unsupported record kind")
        if self.status not in {"OBSERVED", "VERIFIED", "UNKNOWN",
                               "HYPOTHESIS", "STALE", "EXCLUDED"}:
            raise ValueError("unsupported evidence status")
        if (len(self.source_sha256) != 64 or
                any(c not in "0123456789abcdef" for c in self.source_sha256)):
            raise ValueError("source_sha256 must be a lowercase SHA-256")
        if (type(self.line_start) is not int or type(self.line_end) is not int
                or self.line_start < 1 or self.line_end < self.line_start):
            raise ValueError("invalid inclusive source span")
        for name in ("inputs", "outputs", "preconditions", "effects",
                     "child_ids", "unknowns"):
            values = getattr(self, name)
            if not isinstance(values, tuple) or any(
                not isinstance(x, str) or not x.strip() for x in values
            ):
                raise ValueError(f"{name}: tuple of nonempty strings required")
        for relation in self.relations:
            if (not isinstance(relation, tuple) or len(relation) != 3
                    or any(not isinstance(x, str) or not x.strip()
                           for x in relation)):
                raise ValueError("relation must have type, target ID, evidence reference")

    @property
    def logical_id(self) -> str:
        """Source entity identity; unaffected by a new description or revision."""
        return _digest([self.project_id, self.path, self.kind,
                        self.symbol, self.block_key])

    @property
    def version_id(self) -> str:
        """Exact immutable record identity; includes provenance and meaning."""
        return _digest(asdict(self))

    def search_text(self) -> str:
        """One searchable representation; do not repeat the full source code."""
        lines = [f"{self.kind}: {self.symbol} ({self.path})",
                 f"Purpose: {self.purpose}", f"Pseudocode:\n{self.pseudocode}"]
        for label, values in (("Inputs", self.inputs), ("Outputs", self.outputs),
                              ("Preconditions", self.preconditions),
                              ("Effects", self.effects), ("Unknowns", self.unknowns)):
            if values:
                lines.append(f"{label}: " + "; ".join(values))
        if self.relations:
            lines.append("Relations: " + "; ".join(
                f"{kind} {target}" for kind, target, _ in self.relations))
        return "\n".join(lines)

    def envelope(self) -> dict:
        """Validated content and JSON-compatible metadata for a future importer."""
        metadata = asdict(self)
        metadata.pop("pseudocode")
        return {"event_type": "code_memory", "content": self.search_text(),
                "metadata": {"kind": "code_memory",
                             "logical_id": self.logical_id,
                             "version_id": self.version_id,
                             "source_knowledge": metadata}}


def merge_search_hits(hits: list[dict]) -> list[dict]:
    """Merge multiple search paths only for the very same record version.

    Preserve the individual retrieval scores; they need not be comparable.
    The caller must already have enforced workspace, revision and access.
    """
    merged: dict[tuple[str, str], dict] = {}
    for hit in hits:
        key = (hit["workspace_id"], hit["version_id"])
        route = hit["route"]
        if not all(isinstance(x, str) and x for x in (*key, route)):
            raise ValueError("missing retrieval identity")
        if key not in merged:
            merged[key] = {"workspace_id": key[0], "version_id": key[1],
                           "routes": {}}
        routes = merged[key]["routes"]
        score = float(hit["score"])
        if route not in routes or score > routes[route]:
            routes[route] = score
    return list(merged.values())
