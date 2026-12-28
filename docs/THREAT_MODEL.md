# Privacy threat model

Assume a curious researcher can coordinate many local clients, change predicates,
reorder them and restart the service. Trust the operator, host, immutable published
warehouse and verification files. Use only synthetic data. Keep the service on loopback.
There is no authentication. Restrict local file access and backups to the operator.

## Release decision

The population and an independently release-eligible official cohort are reserved
before any custom query. All answers use the same check. A candidate must have at
least ten people. For each previous cohort, either directional difference of one
through nine blocks publication. This covers complements and uneven overlaps.
For example, in the synthetic lab two nested sets of 20 and 21 out of 50 are each
safe alone. Only the first racing request can release. Equal membership can repeat.

Sorted patient pseudonyms define bit positions. A private scope digest binds that
order, key identifier, source metadata and checksums, as-of date, shift configuration,
normalization version and threshold policy. Run IDs and timings have no effect.
Pin the as-of date for repeat builds. Bump the rule or policy version when semantics
change. Different scopes have independent histories. Review cross-release disclosure
before changing keys, versions, dates or data, or serving another warehouse copy.

SQLite BEGIN IMMEDIATE serializes readers that may release. The single history row
stores unique masks and a scope-bound checksum. The transaction commits before the
answer returns. A lost response can therefore reserve a cohort. Membership masks
are sensitive even without names. The marker outside the ledger directory prevents
silent recreation of missing SQLite files. Missing markers with existing files,
malformed history, lock timeouts and storage failures withhold query results.
Stop serving and restore a consistent trusted backup including markers and history
before recovery. Deleting both or rolling back a backup can lose history. Local
checksums cannot defend against a malicious administrator.

## Residual risks

Three or more counts can jointly isolate people. Auxiliary information, timing,
refusals, summary categories and repeated event patterns can aid inference.
This provides no differential privacy. Exact counts, shared history and linear
scanning and rewriting let an attacker consume storage, contend for locks or
deliberately block useful questions. A deployment would need authentication,
quotas, monitoring and cross-release review. Receipts disclose the requested
criteria and should be handled as research records. Dates retain intervals only
within a person. Clinical interpretations remain subject to source quality.
