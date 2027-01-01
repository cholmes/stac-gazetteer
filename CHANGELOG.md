# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
per extension (each extension version lives at its own `vX.Y.Z/` path, per
[stac-extensions](https://github.com/stac-extensions/template) convention).

## [Unreleased]

### Added — `gazetteer` v1.1.0 (additive; every v1.0.0 Collection stays valid)

Five optional Collection fields, for a gazetteer whose rows include street
addresses. Two published ones do: the St. Louis mirror (786,159 rows, levels
0-3) and Bexar County (997,118 rows). Nothing in v1.0.0 forbids that and
nothing in v1.0.0 helps with it, so every client invents the same locale
tables and gets them wrong in the same places.

- `gazetteer:range_encoding` — declares that a row may encode a *range* of
  house numbers (`"2106-2110 Blair Ave"` is one row, and 2108 is not), with
  `pattern`, `separator`, `max_span`, `parity`, `levels`, `classes` and
  optional structured `columns`. Its presence is also the signal that lets a
  client enable address matching at all, since no client can discover that
  fact without reading rows. Measured on the St. Louis index: a client doing
  plain prefix search answers 3% of in-range house numbers; with
  interpolation, 99.6%, taking a 1,600-case blended rate from 79.4% to 99.7%.
- `gazetteer:aliases` — the catalog's own token-folding (`street_suffix`,
  `directional`, `honorific`) and symmetric `equivalences`
  (`["mlk", "martin luther king"]`), inline or by `href`. Replaces a
  hardcoded USPS table that is wrong outside the US.
- `gazetteer:postal_pattern` — an ECMA-262 regex matching a postal code in a
  `name`, with **no default**: five digits is a US ZIP, a French *code
  postal* and a Finnish *postinumero*, and a client that guesses is the bug
  this field exists to remove.
- `gazetteer:classes` — the distinct `class` values present, so a client can
  offer filters without scanning rows.
- `gazetteer:labels` — display labels for classes and levels, optionally per
  language, replacing each client's own one-language label map.

Four optional index columns: `addr_low`, `addr_high`, `addr_parity`,
`postal_code`. One optional asset role: `gazetteer-aliases`. A recommended
feature-class vocabulary, with `intersection` **reserved and deliberately
undefined** — doing it properly needs a row shape this extension does not
have, and getting that wrong in a version is worse than leaving it for one.

- Worked example: `stlouis-addresses-collection.json` — the live St. Louis
  Collection with the five fields added and every other value as published.
- `validate.py` — schemas, examples, the additivity promise, and fourteen
  declarations the schema must refuse.

### Added — `gazetteer` v1.1.0: typo-support builder guidance and `sorting_columns`

One new optional asset field and a "Builder recommendations" section —
no new format, no new asset role. Measured against three live, range-read
catalogs — St. Louis (786,159 rows), Bexar County (997,118 rows) and the
Overture division names index (~5.6M rows, global, multilingual) — in
[cholmes/cng-map-widgets' e15 experiment](https://github.com/cholmes/cng-map-widgets/blob/gazetteer-sidecars/experiments/e15-gazetteer-sidecars/RESULTS.md).

- `gazetteer:sorting_columns` (boolean, asset-scoped) — an honesty field
  about whether the index parquet's own footer declares `sorting_columns`
  for the sort key, which `@cngeo/geocoder-core` checks before trusting
  the range-read path at all. Verified live (2026-12-31): neither St.
  Louis nor Bexar declares it today.
- Builder recommendations: keep native `level`/`population` footer
  statistics; declare `sorting_columns`; publish a `prominent_index` for
  an address catalog — measured to take St. Louis' non-address typo
  resolution from 50% to 94–100% (at 1.50 MiB eager) and Bexar's from 33%
  to 50–56% (at 1.28 MiB), with a documented client-side race to guard
  against; and a hierarchy-contiguous sort, **labelled explicitly as an
  untested idea**, not a recommendation.
- Worked example: `stlouis-addresses-collection.json` gained
  `gazetteer:sorting_columns: false`, matching the live, measured footer.

An earlier draft of this entry also proposed a planning sidecar
(`cng-pqidx/1.0`) and a vocabulary sidecar (`cng-gazvocab/1.0`). Both were
measured in the same experiment and both were dropped by owner decision as
more complexity than they earned: the planning sidecar missed its own
≥10× size gate (measured 2.1–4.3×) and its cold-bytes win duplicates work
the footer path can do itself; the vocabulary sidecar helped on one
catalog and not another, and was 30× over budget on a global one. See the
linked RESULTS.md for the full numbers.

### Added

- `gazetteer` extension, v1.0.0: Collection-level `gazetteer:levels`,
  `gazetteer:normalization`, `gazetteer:sort`, `gazetteer:stats_truncated`,
  `gazetteer:dropped_unnamed`; asset-level `gazetteer:row_groups`,
  `gazetteer:feature_id_column`, `gazetteer:footer_metadata_bytes`,
  `gazetteer:row_group_rows` on the required `gazetteer-index` asset.
  Forbids `gazetteer:*` in Item properties.
- `gazetteer-boundaries` extension, v1.0.0: asset-level `gazetteer:level`,
  `gazetteer:variant`, `gazetteer:geometry_column` (required on any asset with
  role `gazetteer-boundaries`), plus optional `gazetteer:feature_id_column`
  (string or explicit null), `gazetteer:index_key_column`,
  `gazetteer:country_column`, `gazetteer:row_group_rows`,
  `gazetteer:row_groups`, `gazetteer:footer_metadata_bytes`.
- Worked examples: `geoboundaries-cgaz-collection.json` (both extensions, real
  published values) and `fieldmaps-index-only-collection.json` (`gazetteer`
  alone, illustrative).

Written up from
[cholmes/cng-map-widgets#1](https://github.com/cholmes/cng-map-widgets/issues/1).
The v1.1.0 additions above were drafted alongside their implementation in
[`@cngeo/geocoder-core`](https://github.com/cholmes/cng-map-widgets/tree/main/packages/geocoder-core#addresses),
which reads every one of them and has a documented fallback for each, because
no published catalog declares any of them yet.
