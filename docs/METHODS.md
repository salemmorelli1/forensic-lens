# Verification rules and limits

## Trust boundary

Forensic Lens processes ordinary files in an authorized, stable working copy. It does not acquire disks, collect live systems, recover deleted data, run files, inspect remote hosts, or perform identity verification. Keep the source stationary and restrict access to the output location. Reads may affect filesystem access times. Work on copies.

The baseline describes the bytes available at sealing. A file changed before that step can pass every later check. The program cannot detect replacement of both the receipt and an independently retained checkpoint when both are under the same party’s control. Preserve the **latest** checkpoint separately for each case. A valid old receipt paired with its old checkpoint can still describe an obsolete history.

The program never assigns a probability of wrongdoing. A newline, encoding conversion or incomplete copy can produce a mismatch. A person needs to review the circumstances.

## Folder workflow

1. **Seal.** List ordinary files and stream their bytes into Python’s SHA-256 implementation in 1 MiB blocks. Retain relative paths, byte counts and an optional parent path. Reject empty inventories, ambiguous input, missing parents and directed cycles.
2. **Commit the manifest.** The manifest contains a case ID and the sorted file list. Canonical JSON uses sorted keys, ASCII escapes, compact separators and integer values. Hash these bytes to bind the inventory to the custody history.
3. **Record a custody event.** The first event is `Seal` with a zero predecessor. Later `Transfer` events require the current holder as actor and a different receiving alias. Sequence numbers start at 1. UTC times strictly increase. Each event includes the manifest digest and the previous event digest. The event digest covers every field except its own `hash`.
4. **Retain the receipt.** The expected checkpoint is the SHA-256 of the **exact written receipt file**, including whitespace. Each handoff rechecks every file and emits a fresh receipt containing the whole history. A missing file, extra file, changed file, broken log or mismatched checkpoint prevents a handoff. A transfer records an assertion about custody. It does not copy files or collect a recipient signature.
5. **Audit.** Recompute file hashes using local enumeration. A receipt-supplied string is never used as a path to open in folder mode. A wrong but syntactically valid checkpoint makes the comparison provisional and prevents all clearance. A malformed manifest, invalid input, failed enumeration or existing output stops the command. A malformed custody history inside a readable receipt triggers a case finding. Invalid histories are omitted from the verified timeline.

The exercise adapter instead checks the original Cyber Evidence Lab’s individual `Collect`, `Preserve` and `Review` records against a precomputed teaching manifest. Its bundled checkpoint identifies the known exercise. It is public test data, unsuitable as an independent trust anchor for another case.

## Interpreting the model

Each row carries separate `content`, `custody` and `lineage` fields plus one primary `finding`. The primary finding prioritizes a content problem, then a custody issue, a blocked source and a case checkpoint issue. A row clears only when all applicable checks pass. Check-specific counts can overlap. The HTML tiles and review queue use one primary finding per file.

Declared links form a forest. The JSON map gives each derivative one immediate parent using paths relative to the working copy. Parent-first traversal propagates a failed ancestor to descendants in linear graph time. A root represents an item with no declared parent. A valid link is evidence of a consistent declaration. It cannot prove the actual editing history. Equal measured digests are grouped independently. They do not create links.

An unlisted path goes to review. A rename typically appears as an absent old path and a new unlisted one. Empty directories, ordinary timestamps, permissions, alternate streams, ownership, extended attributes, external content inside archives and deleted sectors are outside the inventory. Reports never include bytes from a folder audit. Their metadata is still sensitive.

## Supported inputs

- Plain local files, at most 10,000 directory entries including subdirectories. Receipt and parent-map inputs are capped at 16 MiB each. Case histories allow up to 2,048 events. Browser spot checks use a separate 32 MiB limit.
- Use portable relative names without control characters or Windows-reserved components. The reader refuses linked roots. Nested symlinks, Windows reparse points, special files and detected device crossings cause an incomplete baseline or review finding. Keep network mounts, hard links, bind mounts and active sync services out of the case.
- File identity and metadata checks catch some changes during reading. No atomic filesystem snapshot or adversarial race protection is provided. A concurrent change can invalidate the exercise. Repeat the audit on a stable copy.
- Output parents must exist. Use a new path outside the source tree. If a write is interrupted, consider the entire partial bundle incomplete. A checksum list beside the reports helps check copying. It does not establish authorship.

## Design references

- [NIST IR 8387, Digital Evidence Preservation](https://nvlpubs.nist.gov/nistpubs/ir/2022/NIST.IR.8387.pdf) discusses custody, separate storage of hashes and interpreting a failed comparison.
- [NIST SP 800-86, Guide to Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final) provides general incident-response context.

These publications informed the research design. The project has no institutional endorsement or forensic certification.
