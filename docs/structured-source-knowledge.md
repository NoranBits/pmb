# Structured source knowledge (version 1)

Generic, opt-in extension. No project-specific code or memory data is included.
The codec is implemented in `src/pmb/core/code_memory.py`. It does not yet
change SQLite, LanceDB or MCP behavior, or automatically scan a repository.

## Record shape
- Logical ID: hash of project, normalized relative path, kind, qualified symbol
  and parser-defined block identity. Moves/renames require explicit alias mapping.
- Version ID: hash of the complete record, including revision, source digest,
  source span, semantics, extractor version and evidence status.
- Meaning: purpose, inputs, outputs, preconditions, effects, ordered pseudocode,
  unknowns. Pseudocode must preserve each conditional branch, loop, error,
  early return, ordering, concurrency and side effects. Unsupported behavior
  remains unknown rather than fabricated.
- Hierarchy: root/folder/file/symbol/block, parent ID and children IDs.
  Containers may use a synthetic span and digest of a canonical child manifest,
  explicitly identified by the importer; source claims must use real file spans.
- Relations: typed target logical ID and evidence reference. Cross-folder edges
  are distinct from containment. A parent summary links children instead of
  copying every child's text.
- Search: one Markdown-compatible text view for lexical/vector retrieval; typed
  metadata for exact lookup, hierarchy and source evidence.

## Persistence integration contract (not implemented yet)
PMB upstream uses append-only EventStore events, native event ULIDs, JSON
metadata, a derived LanceDB index, and event edges. Reuse these. Add a dedicated
code_memory event write API with a transactionally unique (workspace, version ID)
mapping to the original PMB event ULID. Exact retries return the same event, but
distinct source records or versions must never silently overwrite or collapse.
Do not send these records through record_fact semantic dedup. Inspect all
maintenance, decay, consolidation, archive, graph and dedup sweep paths; exclude
code_memory from similarity-based merging, including explicit sweep requests.
Protect source knowledge from automatic conversation-memory promotion/expiry.
Validate and recursively redact user-authorized content BEFORE final identity
calculation; fail closed when redaction would invalidate evidence. Nested
metadata is not covered by the existing shallow redact_metadata. The codec does
not perform authorization or secret detection.

The future importer must atomically insert canonical data under a single writer
or transactional uniqueness, then enqueue the derived indexes and verify
readback. Reuse the existing outbox where appropriate; accepted is not indexed.
Track index failures, retry idempotently, invalidate ancestors and reverse
dependencies only when changed. No automatic external model calls.

## Retrieval and contradiction
Filter authorized project/revision/status before exposure, then exact IDs and
symbols, hierarchy, lexical, vectors, and graph as appropriate. Merge hits only
by (workspace, version ID), preserving per-route rank/score. Two similar
sentences can be opposites: never equate cosine similarity with identity or truth.
Same logical ID at another revision is a separate version. Current version must
be resolved from authoritative snapshot, not recency or similarity. Flag
contradictory assertions for explicit evidence review. Unknown/missing edges
remain visible. Context assembly is bounded by the caller's token budget.

## Verification
The supplied unit tests cover stable and distinct identity, validation,
serialization and cross-workspace/version retrieval merging. They do not
establish end-to-end PMB persistence or recall; these require additional
integration, migration, crash/retry, stale revision and dedup-sweep tests.
