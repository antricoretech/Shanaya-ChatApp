# Reviewer Assignment-Key Handling

Reviewer assignment mappings are owner-only artifacts. Packet contents and
blank scoring templates may be shared only after separate owner authorization;
assignment mappings never accompany them.

## Local storage

The default private directory is `~/.shanaya-review-keys`, created with mode
`0700`. Key files are created exclusively with mode `0600`, without following
symbolic links or overwriting existing keys. The directory must be owner-owned
and outside the repository. An alternate absolute path can be provided through
`SHANAYA_REVIEW_KEY_DIR`, subject to the same checks. Do not place this
directory under a synced folder, shared project directory, or source checkout.

`apps/api/scripts/prepare_quality_review.py` now writes randomized assignment
mappings only to this private directory. It uses an unpredictable assignment
by default; the optional deterministic seed is for isolated tests. The
blinded packet and score sheet remain separate from the key. Reblinding a
packet creates a new version and a new private key; existing evidence is not
overwritten.

## Task 006.3 and inherited Task 005.1 artifacts

The Task 006.3 v1 owner mapping was untracked but had permissive file mode. Its
exact bytes were copied to owner-only storage and verified by digest before the
worktree copy was removed. A separately randomized v2 packet and blank score
sheet were prepared. They have not been shared or scored.

The Task 005.1 owner mapping was found in the approved Task 006.3 Git tree. It
was copied byte-for-byte to owner-only storage before removal from the active
Task 006.4 branch. The existing Git history is intentionally unchanged, so the
historical mapping must be treated as compromised. Task 005.1 documentation
records zero qualified human reviews and no outreach. Preserve the historical
packet and acceptance evidence; regenerate and reblind a new packet with a
fresh private key before any future sharing. Do not use the inherited mapping
to unblind a future review.

The restricted local migration audit is stored beside the private keys and
contains only artifact identifiers, byte counts, hashes, and verification
status. It does not contain key contents. No reviewer was contacted and no
packet was distributed.
