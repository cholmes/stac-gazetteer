# Gazetteer Extension Specification

- **Title:** Gazetteer
- **Identifier:** <https://cholmes.github.io/stac-gazetteer/gazetteer/v1.1.0/schema.json>
- **Field Name Prefix:** gazetteer
- **Scope:** Collection, Catalog
- **Extension [Maturity Classification](https://github.com/radiantearth/stac-spec/tree/master/extensions/README.md#extension-maturity):** Proposal
- **Owner**: @cholmes

This document explains the Gazetteer Extension to the [SpatioTemporal Asset
Catalog](https://github.com/radiantearth/stac-spec) (STAC) specification.

A **gazetteer** is a names index: a sorted parquet file that lets a client do
place-name search ("liechtenstein" -> Liechtenstein, a bbox) over plain HTTP
range requests, with no server and no database. This extension is what
`table` is to tabular data: putting its URI in `stac_extensions[]` is the
declaration "this Collection is searchable by name."

**v1.1.0 adds five optional Collection fields and four optional index
columns, all additive.** Every v1.0.0 Collection validates against v1.1.0
unchanged and means exactly what it meant. What they are for: a gazetteer
whose rows include **street addresses** — two published ones do — forces a
client into a pile of locale-specific guesses that have nothing to do with
STAC and everything to do with the publisher's own data. This version lets
the publisher state them instead. See
[Addresses, and what a client would otherwise hardcode](#addresses-and-what-a-client-would-otherwise-hardcode).
It also adds one optional asset field, `gazetteer:sorting_columns`, and a
[Builder recommendations](#builder-recommendations) section of guidance a
publisher can follow with no new schema surface at all — most pointedly,
that a `prominent_index` asset (already in v1.0.0) is what makes typo
resolution work well on an address catalog.

This extension describes **search to a bounding box**, nothing more. Request a
polygon outline for a result instead of a bbox? That's the companion
[`gazetteer-boundaries`](../../gazetteer-boundaries/v1.0.0/README.md)
extension, which is additive on top of this one. A publisher who only wants
"search box that flies the map to a bbox" needs nothing from that second
extension at all.

This is a **Collection-level extension**. A client should never expect
`gazetteer:*` fields in Item properties, and this schema forbids them there.

- Examples:
  - [geoBoundaries CGAZ Collection](../../examples/geoboundaries-cgaz-collection.json):
    both extensions together, every value real
  - [FieldMaps index-only Collection](../../examples/fieldmaps-index-only-collection.json):
    `gazetteer` alone, no boundary assets tagged
  - [St. Louis address Collection](../../examples/stlouis-addresses-collection.json):
    v1.1.0's five new fields on a **real, live** 786,159-row gazetteer that
    publishes street addresses and parcel ranges
- [JSON Schema](schema.json)
- [Changelog](../../CHANGELOG.md)

## What this schema cannot check

**Read this before treating a passing validator as proof a catalog works.**

The requirement that actually makes a gazetteer usable is that its index
asset's rows ascend by `name_norm` (or whatever column `gazetteer:sort`
names), compared **byte-wise on its UTF-8 encoding** — not locale collation —
and that `name_norm` was produced by exactly the normalization named in
`gazetteer:normalization`:

```
NFD -> strip combining marks (\p{M}) -> lowercase
    -> keep only [\p{L}\p{N} '-] -> collapse whitespace -> trim
```

**No JSON Schema can express "this column is sorted a particular way" or "this
column's values were produced by this specific function," and no STAC
validator will check it.** A Collection can satisfy every requirement in this
document — the right fields, the right types, a `gazetteer-index` asset — and
still be unusable, because the parquet behind the asset is not actually sorted
that way, or `name_norm` was produced by a different normalization than it
claims.

**Schema conformance here is necessary but not sufficient.** A client
implementing a binary search against `gazetteer:sort` is trusting the
publisher's claim about the sort, not something this extension verified. Treat
a passing validator as "the metadata is well-formed," not as "this gazetteer
works." A separate conformance checker — one that actually opens the parquet
file and verifies the declared sort order and normalization against the
stored bytes — is required to make that second, stronger claim, and is tracked
as follow-on work alongside this extension (see
[cholmes/cng-map-widgets#1](https://github.com/cholmes/cng-map-widgets/issues/1)).

## Fields

The fields in the table below can be used in these parts of STAC documents:

- [x] Catalogs
- [x] Collections
- [ ] Item Properties (incl. Summaries in Collections) — **explicitly forbidden**, see above
- [x] Assets (for Collections only, specifically the `gazetteer-index` asset)
- [ ] Links
- [ ] Bands

### Collection fields

| Field Name | Type | Description |
| --- | --- | --- |
| gazetteer:levels | \[integer] | **REQUIRED.** The admin levels present in the gazetteer, e.g. `[0, 1, 2]`. |
| gazetteer:normalization | string | **REQUIRED.** Identifier for the normalization algorithm that produced the sort column(s), e.g. `"nfd-strip-marks-lower/1"`. The most load-bearing field in this extension — see [What this schema cannot check](#what-this-schema-cannot-check). |
| gazetteer:sort | string \| \[string] | **REQUIRED.** The index column, or ordered list of columns, the index asset's rows ascend by. The spec mandates byte-wise UTF-8 ordering on the first column, never locale collation. |
| gazetteer:stats_truncated | boolean | Honesty field: whether published row-count/level statistics are known to be incomplete. |
| gazetteer:dropped_unnamed | integer | Honesty field: count of unnamed rows the publisher dropped from the index (e.g. geoBoundaries drops 37 unnamed ADM2 rows and says so). |
| gazetteer:range_encoding | object | **v1.1.0.** Declares that rows may encode a *range* of house numbers, and how. Also the signal that switches address matching on at all. See [Addresses](#addresses-and-what-a-client-would-otherwise-hardcode). |
| gazetteer:aliases | object | **v1.1.0.** The catalog's own token-folding and equivalence table — street-suffix abbreviations, directionals, honorifics, local nicknames. Inline, or `{ "href": … }`. |
| gazetteer:postal_pattern | string | **v1.1.0.** An ECMA-262 regular expression matching a postal code inside `name`. **No default:** absent means a client reports none. |
| gazetteer:classes | \[string] | **v1.1.0.** The distinct values of the `class` column, so a client can offer filters without scanning rows. |
| gazetteer:labels | object | **v1.1.0.** Display labels for classes and levels, optionally per language. |

### Asset fields

Apply to the asset(s) with `"roles": ["gazetteer-index"]`. **At least one such
asset is required** on any Collection declaring this extension.

| Field Name | Type | Description |
| --- | --- | --- |
| gazetteer:row_groups | integer | **REQUIRED** on a `gazetteer-index` asset. Number of row groups in the index parquet, for range-read planning. |
| gazetteer:feature_id_column | string | Name of the index's stable per-row id column. Defaults to `feature_id` when absent (geoBoundaries publishes `shape_id`). |
| gazetteer:footer_metadata_bytes | integer | Size in bytes of the thrift footer alone (not footer + page index) — what a range-reading client should request. |
| gazetteer:row_group_rows | integer | Rows per row group, when uniform. Required for the `geometry_ref` fast path used by `gazetteer-boundaries`. |
| gazetteer:sorting_columns | boolean | **v1.1.0.** Honesty field: whether the parquet footer itself declares `sorting_columns` for the sort key ascending. See [Builder recommendations](#builder-recommendations) below — a client may refuse to range-read an index that does not declare this. |

**v1.1.0** defines one further asset role, `gazetteer-aliases`: a JSON
document holding a `gazetteer:aliases` value, for a folding table big enough
that inlining it would bloat a Collection document every client fetches. It
is an alternative to `gazetteer:aliases.href` and means the same thing; a
Collection declaring both is ill-formed, and a client SHOULD prefer the
explicit `href`.

An optional second index asset may carry `"roles": ["gazetteer-index",
"prominent"]`: a small, eager-loaded strict subset of the index, same schema
and sort, enabling a client to do a fast initial search wave before the full
(or range-read) index has loaded. This extension places no additional
requirements on it beyond what applies to any `gazetteer-index` asset above.

Other fields commonly present on a `gazetteer-index` asset — `table:columns`,
`table:row_count` (from the [table
extension](https://github.com/stac-extensions/table)), `file:size`,
`file:checksum` (from the [file
extension](https://github.com/stac-extensions/file)) — are reused from those
extensions rather than reinvented here. Declare them alongside
`gazetteer:row_groups`, not as substitutes for it.

## Index column contract

The fields above describe the asset. The table below describes the **columns
inside that parquet file** — not expressible in JSON Schema at all, since
schema.json only sees STAC JSON, never the parquet's own schema. Document
these via `table:columns` (from the table extension) on the asset, and treat
this list as the contract a conformance checker would verify.

| Column | Status | Notes |
| --- | --- | --- |
| `name` | **Required** | Display name, as published. |
| `name_norm` | **Required** | The sort key. See `gazetteer:normalization`. |
| `level` | **Required** | Admin level, matching one entry of `gazetteer:levels`. |
| `feature_id` | **Required** | Stable per-row id. Actual column name given by `gazetteer:feature_id_column` when it differs from `feature_id`. |
| `bbox` | **Required** | The result bounding box. |
| `country` | Recommended | ISO country code, for ranking and filtering. |
| `country_name` | Recommended | Country display name, for dropdown context. |
| `parent_name` | Recommended | Immediate parent's display name, for dropdown context. |
| `area_km2` | Recommended | Used to rank larger places first. |
| `source` | Recommended | Per-row publisher/source attribution, when it varies by row. |
| `name_lang` | Optional | Language/script tag for `name`, when the catalog is multilingual. |
| `alt_of` | Optional | Marks a row as an alternate name of another row. |
| `class` | Optional | A publisher-defined feature class. |
| `population` | Optional | Used as a secondary ranking signal. |
| `parent_id` | Optional | Stable id of the immediate parent row. |
| `addr_low` | Optional | **v1.1.0.** Low house number of a range row, as an integer. Column name overridable via `gazetteer:range_encoding.columns.low`. |
| `addr_high` | Optional | **v1.1.0.** High house number of a range row. |
| `addr_parity` | Optional | **v1.1.0.** `"even"`, `"odd"` or `"mixed"` for one row, overruling the Collection-level `parity` for that row. |
| `postal_code` | Optional | **v1.1.0.** The row's postal code as a column, when the publisher has it. A client that finds this column has no need of `gazetteer:postal_pattern`, which exists for the far more common case of a postal code embedded in a formatted `name`. |

Requiring all of these to claim conformance is deliberately avoided: a client
can degrade gracefully on every recommended or optional column, and demoting
them is what makes adoption realistic.

## Addresses, and what a client would otherwise hardcode

Everything above describes searching for a *place*. Two published
gazetteers index street **addresses** in the same sorted file, at their own
`level` and `class`:
[St. Louis](https://data.source.coop/tge-labs/st-louis-open-data-mirror/government/stlouis-gazetteer/collection.json)
(786,159 rows, levels 0–3) and
[Bexar County](https://data.source.coop/isaaccorley/210maps/boundaries/bexar-gazetteer/collection.json)
(997,118 rows, levels 1–3). Nothing in v1.0.0 forbids that, and nothing in
v1.0.0 helps with it either.

The five fields below exist because a client that does address matching well
against those catalogs has to know things only the publisher knows — and in
the absence of a way to declare them, every client invents the same tables
and gets them wrong in the same places. This is not hypothetical. The
implementation these fields were drafted from
([cholmes/cng-map-widgets](https://github.com/cholmes/cng-map-widgets))
generalizes a working client that shipped a hardcoded `/\b(78\d{3})\b/` — a
San Antonio ZIP prefix — into a St. Louis deployment, where it silently
reported no postal code for every address and would have reported a wrong one
for any Texas address that reached it. A regex is a cheap thing to get
wrong; a *catalog field* is a cheap thing to state.

### Why ranges need declaring at all

A gazetteer built from parcel data stores one row per **run** of addresses:

```
name       = "2106-2110 Blair Ave, St. Louis, MO 63106"
name_norm  = "2106-2110 blair ave st louis mo 63106"
```

A query for `2108 Blair Ave` cannot find that row by prefix. It is not merely
that 2108 is absent — it is that the row sorts nowhere near it. Byte-wise
UTF-8 order, which this extension mandates, puts `-` (0x2D) above a space
(0x20), so `"2106-2110 blair ave"` sorts **after** every `"2106 <letter>"`
row. The only way to reach it is to probe the plausible `low` values, and
that means knowing three things: that ranges exist, how wide they get, and
whether a range covers one side of the street or both.

Measured against the St. Louis gazetteer over a 1,600-case harness, a client
doing plain prefix search answered **3%** of house numbers that fall inside a
range. The same client with range interpolation answered **99.6%**, taking
the blended rate across all five categories from **79.4% to 99.7%**. The
margin between a declared `max_span` and a guessed one is not accuracy — a
client can guess high and still be right — it is **range reads**: in that
corpus the span is 2 at the median and 1,298 at the maximum, so a guess that
covers the tail costs every address query a window it almost never needs.

### `gazetteer:range_encoding`

```json
"gazetteer:range_encoding": {
  "pattern": "low-high-prefix",
  "separator": "-",
  "max_span": 1298,
  "parity": "preserved",
  "levels": [3],
  "classes": ["address"],
  "columns": { "low": "addr_low", "high": "addr_high", "parity": "addr_parity" }
}
```

| field | required | notes |
| --- | --- | --- |
| `pattern` | **yes** | `"low-high-prefix"` — `name_norm` begins `LOW<separator>HIGH ` and the address follows. Or `"none"`: ranges live only in the structured columns (see the warning below). |
| `separator` | no | Default `"-"`. Its byte value decides where range rows sort; see above. |
| `max_span` | no | The largest `high - low` in the index. The publisher knows it; a client otherwise guesses, and pays for the guess on every query. `0` means no row encodes a range. |
| `parity` | no | `"preserved"` (a range is one side of the street: 2106-2110 is 2106, 2108, 2110, **not** 2107), `"mixed"`, or `"unknown"`. Default `"unknown"` — the conservative choice, because a wrong `"preserved"` makes half the addresses on a street unanswerable. |
| `levels`, `classes` | no | Which rows to even test. Narrowing is an optimization, never a correctness requirement. |
| `columns` | no | Names of the optional structured columns below. |

**Its presence is itself a signal.** A client has no way to discover that an
index contains address ranges without reading rows, so declaring this field
is what lets address matching default to *on* for a catalog that has
addresses and *off* for one that does not. A gazetteer of countries and
provinces declares nothing and pays nothing.

#### Finding is not parsing

`addr_low` / `addr_high` make a range row **parseable** without a regex, and
they are the right answer for a catalog whose `name` format is unusual. They
do **not** make it findable: what locates the row is its `name_norm` sorting
under its own `low`. A catalog that sets `pattern: "none"` and relies on the
columns alone is telling clients, honestly, that its range rows cannot be
reached by prefix search — which may be fine if its consumers scan, and is a
dead end for a browser doing range reads. State `"low-high-prefix"` if the
name carries the range, because it almost certainly does.

### `gazetteer:aliases`

The folding a client applies to a query before searching: suffix
abbreviations, directionals, honorifics, and the local names that no standard
table contains.

```json
"gazetteer:aliases": {
  "locale": "en-US",
  "folding": {
    "street_suffix": { "avenue": "ave", "boulevard": "blvd", "street": "st" },
    "directional":   { "north": "n", "south": "s", "east": "e", "west": "w" },
    "honorific":     { "saint": "st", "mount": "mt", "fort": "ft" }
  },
  "equivalences": [["mlk", "martin luther king"]]
}
```

Or, when the table is large enough to be worth a request of its own,
`{ "href": "./aliases.json" }`, or an asset with `"roles": ["gazetteer-aliases"]`.

- **`folding` is one-way and whole-token.** `"st"` must never fire inside
  `"street"`. Group names are publisher-defined; a client applies every
  group's mappings whether or not it recognises the group. Three names are
  RECOMMENDED because a client may read them *by* name: `street_suffix`,
  `directional` (which also drives an add-or-remove-a-directional retry) and
  `honorific`.
- **`equivalences` is symmetric and may be multi-token.** This is where
  `["mlk", "martin luther king"]` belongs — a fact true of St. Louis, false
  as a general rule, and unknowable to any client.
- **A declared table replaces a client's built-in one; it does not merge
  with it.** A publisher that declares one knows its data's conventions, and
  a silent merge reintroduces exactly the assumptions the declaration exists
  to remove. A client with no declared table and an unrecognized `locale`
  should fold **nothing**: turning "boulevard" into "blvd" against a Japanese
  gazetteer is a wrong answer, not a graceful degradation.

### `gazetteer:postal_pattern`

```json
"gazetteer:postal_pattern": "\\b(\\d{5})(?:-\\d{4})?\\b"
```

An ECMA-262 regular expression matching a postal code inside a row's `name`.
Capture group 1 is the code when present; otherwise the whole match. Keep to
the portable subset — no lookbehind, no named groups, no backreferences — so
non-JavaScript clients can compile it.

**There is deliberately no default.** Five digits is a US ZIP, a French *code
postal*, a Finnish *postinumero* and a Japanese postcode without its dash,
and they are not interchangeable. A client with no declared pattern reports
no postal code, which is honest; a built-in "sensible default" is the same
bug as the hardcoded one, with a wider blast radius. Where a publisher has
the code as data rather than embedded in a formatted name, publish the
optional `postal_code` **column** instead and skip this field.

A postal-code *row* — a row whose geometry is the postcode area, which the
St. Louis gazetteer publishes at level 1 — is a different thing again, and is
a feature class: see below.

### `gazetteer:classes` and `gazetteer:labels`

```json
"gazetteer:classes": ["address", "street", "municipality", "neighborhood",
                      "ward", "postal", "precinct", "landmark", "park", "school", "poi"],
"gazetteer:labels": {
  "default_language": "en",
  "classes": {
    "address": { "en": "Address", "es": "Dirección" },
    "street":  { "en": "Street",  "es": "Calle" },
    "postal":  { "en": "ZIP Code", "es": "Código postal" }
  },
  "levels": { "0": { "en": "Municipality" }, "3": { "en": "Address" } }
}
```

`gazetteer:classes` lets a client build filter chips without scanning rows.
`gazetteer:labels` replaces the map of "class or level → words on a button"
that every client otherwise writes for itself, and which is wrong twice over:
it is in one language, and it enumerates one catalog's vocabulary. A client
with no declared label falls back to the raw `class` string — renderable, and
honest — never to a label of its own invention.

#### Feature classes: a recommended vocabulary

`class` is publisher-defined and this extension does not constrain it. But
clients do behave differently per class, so agreeing on the common ones is
worth something. Recommended values, with the meaning a client may assume:

| `class` | meaning | what a client may assume |
| --- | --- | --- |
| `address` | one address, or (with `range_encoding`) a run of them | the `bbox` is a parcel or a run of parcels; interpolation applies |
| `street` | a named way | the `bbox` is the street's extent; its long axis is the street |
| `postal` | a postal-code area | the `bbox` is the whole area; the `name` is the code |
| `locality`, `municipality`, `neighborhood` | populated places and their parts | ordinary place search |
| `landmark`, `park`, `school`, `poi` | named features | the `bbox` may be a point (`xmin == xmax`) |
| `intersection` | **reserved, not yet defined** | see below |

**Intersections are deliberately out of scope for v1.1.0.** "12th and
Market" is one of the most common things a person types at a city map, and
none of the published gazetteers index it. Doing it properly needs a row
shape this extension does not have — two street references and a point, with
a canonical ordering so "12th and Market" and "Market and 12th" normalize to
the same `name_norm` — and getting that wrong in a version is worse than
leaving it for one. The `intersection` class name is reserved so a publisher
that wants to experiment does not pick a name a later version contradicts.

### A worked example, and what it is missing

[`examples/stlouis-addresses-collection.json`](../../examples/stlouis-addresses-collection.json)
is the **live** St. Louis Collection with these five fields added, and every
other value exactly as published: 786,159 rows, 192 row groups of 4,096, a
167,506-byte footer, `nfd-strip-marks-lower/1`, no boundary assets at all.
Its `gazetteer:range_encoding.max_span` of 1,298 and `parity: "preserved"`
are measured from its 16,476 range rows (16,454 of which have
`low % 2 === high % 2`), not chosen.

Worth noticing about it:

- **Zero `gazetteer-boundaries` assets, and that is the point.** A client
  resolving one of these rows gets the row's own bbox, which for an address
  or a POI *is* the extent as published — not a stand-in for a polygon
  nobody fetched.
- **No `addr_low`/`addr_high` columns.** The real catalog does not publish
  them, so the example does not claim them: the `low-high-prefix` pattern is
  doing all the work. Adding the columns would be a strict improvement and a
  republish, not a breaking change.
- **`gazetteer:postal_pattern` is the one field here that changes an answer
  rather than a cost.** Without it, a client reports no postal code for
  "2108 Blair Ave, St. Louis, MO 63106" even though the code is sitting in
  the string.
- **`gazetteer:sorting_columns: false` is measured, not assumed.** The live
  footer does not declare `sorting_columns` today (verified 2026-12-31) —
  see [Builder recommendations](#builder-recommendations) below for what
  that costs a client.

## Builder recommendations

Things a `gazetteer-index` parquet should do that no schema here can check
— joining the
[What this schema cannot check](#what-this-schema-cannot-check) list above.
Measured against real catalogs, not speculative: full numbers in
[cng-map-widgets' e15 experiment](https://github.com/cholmes/cng-map-widgets/blob/gazetteer-sidecars/experiments/e15-gazetteer-sidecars/RESULTS.md),
against the St. Louis gazetteer (786,159 rows, range-read) and Bexar County
(997,118 rows, range-read).

- **Keep native per-row-group statistics on `level` and `population`** (or
  whatever columns your ranking uses), even though this extension does not
  require either column's *values*. They are what lets a client fall back
  to footer-only bounds for ranking when it cannot, or chooses not to, read
  a row's geometry.
- **Declare `sorting_columns` in the parquet footer** for the sort key
  ascending (the sort guarantee `gazetteer:sort` makes above) — this is
  native Parquet row-group metadata, not a STAC field, and no JSON Schema
  here checks it directly; `gazetteer:sorting_columns` above is the honesty
  field a publisher can use to say whether it did. It matters because a
  reader is entitled to refuse the consequence of skipping it:
  `@cngeo/geocoder-core` falls back to a full load, with a warning, on an
  index whose footer does not declare it. Verified against the live St.
  Louis and Bexar footers (2026-12-31): **neither declares it today.**
- **Publish a `prominent_index` for an address catalog** (a small, eager,
  strict subset — already specified above under "Asset fields") —
  measured against a combined non-address typo corpus, it takes St.
  Louis' resolution rate from 50% to 94–100% at a 1.50 MiB eager cost, and
  Bexar's from 33% to 50–56% at 1.28 MiB. One caveat worth carrying forward
  rather than re-deriving: a client that eagerly preloads a prominent
  subset must not let an address-specific probe (a house-number lookup) be
  answered from that subset while the main index is still opening in the
  background — a real race `@cngeo/geocoder-core` hit and fixed. A reader
  implementing this pattern independently should expect the same failure
  mode until it guards against it.
- **A hierarchy-contiguous sort** — grouping rows so a parent and its
  children land in adjacent row groups, rather than sorting by `name_norm`
  alone — was proposed as a way to make whole-hierarchy reads cheaper, but
  **was never built or measured** in the experiment behind this section.
  Labelled here as an untested idea, not a recommendation: record it for
  whoever picks it up next, not as guidance to follow yet.

## Relation types

This extension defines no `rel` types.

## Contributing

All contributions are subject to the
[STAC Specification Code of Conduct](https://github.com/radiantearth/stac-spec/blob/master/CODE_OF_CONDUCT.md).
For contributions, please follow the
[STAC specification contributing guide](https://github.com/radiantearth/stac-spec/blob/master/CONTRIBUTING.md).
