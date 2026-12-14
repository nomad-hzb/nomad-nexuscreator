# Changelog

## [0.2.1] - 2026-12-14

### Changed
- The package's `Repository` URL is its mirror on GitHub, `nomad-hzb/nomad-nexuscreator`, so that
  the CI of NOMAD distributions (nomad-plugin-tests, which only clones from github.com, gitlab.com
  and gitlab.mpcdf.mpg.de) can run its tests. Development stays on Codebase (`Development` URL).
  No code changes.

## [0.2.0] - 2026-12-11

First release on PyPI.

### Added
- Recipes (`*.nxc.yaml`, NeXusCreator 2.2): a recipe uploaded with its raw data and definition is
  run in NOMAD's worker with NeXusCreator, and its output is processed as an entry of the same
  upload. The recipe's entry (`NeXusCreatorRecipe`) records the status (`converted`,
  `already_converted`, `not_run`, `failed` and why), what the recipe asks for, the files written and
  the end of NeXusCreator's log. Paths can't leave the upload; an existing output isn't converted
  again, so reprocessing writes nothing; uploaded recipes are never changed; ICAT layouts
  (`proposal_number`) and published uploads are refused. Options `run_conversion`, `max_log_lines`.
- The app «HZB NeXus files» (Explore, category Experiment): the files this plugin took, with
  filters by application definition, sample, measurement date, validation status, profile, errors,
  warnings, rule codes and fingerprint, NeXusCreator version, upload time and author, and a
  dashboard.

### Changed
- Needs `nexuscreator[validator]` 2.2 or later.
- Empty text in a file (an unanswered sample name) is stored as no value.

### Fixed
- Recipes are parsed after the upload's other entries (`execution_order` 1). NOMAD 2.0.2 parses
  level-0 entries twice in an upload's processing (`next_parser_level or min_level` in its
  workflows treats level 0 as none), so a recipe found its own output on the second pass and
  reported `already_converted`.

## [0.1.0] - 2026-12-07

- Parser for the NeXus files NeXusCreator writes and for files that declare HZB's definitions
  (`NXeis`, `NXeis_operando`), with NeXusValidator's verdict in the entry (not released on PyPI).
