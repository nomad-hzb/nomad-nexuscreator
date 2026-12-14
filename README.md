# nomad-nexuscreator

NeXusCreator in [NOMAD](https://nomad-lab.eu): a NOMAD plugin that turns the NeXus files written by
[NeXusCreator](https://codebase.helmholtz.cloud/hzb/research_data_management/hzb-nexus-suite/nexuscreator)
into NOMAD entries, with [NeXusValidator](https://codebase.helmholtz.cloud/hzb/research_data_management/hzb-nexus-suite/nexusvalidator)'s
verdict on each file, and converts raw data uploaded with a NeXusCreator recipe. Part of the
HZB NeXus Suite.

## What it does

When a `.nxs`/`.h5` file is uploaded to a NOMAD (Oasis) with this plugin, its parser takes:

- every NeXus file with an entry that declares one of **HZB's application definitions**
  (`NXeis`, `NXeis_operando`, from hzb-nexus-definitions, bundled with NeXusValidator). NOMAD's
  own NeXus parser (pynxtools) doesn't know them;
- every other file **NeXusCreator** wrote (root `@creator`), if pynxtools isn't installed in that
  NOMAD. Where it is, pynxtools reads those with the definitions it knows
  (`claim_all_nexuscreator_files` changes this).

The entry (`NeXusCreatorFile`) holds the file's creator and version, its root entries (name,
definition, title, start and end time, sample name) and NeXusValidator's verdict: status, profile,
fingerprint, definition trees with their versions and commits, counts and the first findings. The
file itself stays in the upload.

Validation goes through NeXusCreator's Python API (`nexuscreator.validation.check_nexus_file`), so
NOMAD, NeXusCreator, NeXusValidator and NeXusEditor give the same report for a file: same profile,
same fingerprint.

## Finding the files: the app «HZB NeXus files»

An app in NOMAD's *Explore* menu (category *Experiment*, path `hzb-nexus-files`) lists the files
this plugin took, with filters by application definition (`NXeis`, `NXeis_operando`, ...), sample,
validation status and profile, errors and warnings, rule codes of the findings, NeXusCreator
version, upload time and author; and a dashboard of definitions, statuses, rules and measurement
dates. NOMAD searches only scalar quantities of a plugin's schema, so a file's definitions are
searched through its entries (`data.entries.definition`).

## Converting in NOMAD: recipes (`*.nxc.yaml`)

A recipe records one NeXusCreator conversion: input, definition (with its SHA-256), output,
options and the answers to the definition's `?"..."` questions, with paths relative to it.
NeXusCreator writes one with `nxc -n ... --write-recipe`. Upload a folder that holds the recipe,
its raw data and its definition, and the recipe parser:

1. runs the conversion through NeXusCreator's API (`nexuscreator.recipe.load`, then
   `execute_conversion`), so every parser and beamline of NeXusCreator works;
2. writes the output into the upload, where the recipe says, and has NOMAD process it: the `.nxs`
   gets an entry of its own (from the parser above, or pynxtools');
3. keeps an entry for the recipe (`NeXusCreatorRecipe`): status, the recipe's input, definition,
   output, beamline, options and answers, the files written and the end of NeXusCreator's output.

Rules:

- the recipe's paths can't leave the upload;
- a recipe whose output is already in the upload isn't run again (status `already_converted`):
  reprocessing writes nothing, and a conversion uploaded with its recipe stays as it is. To
  convert again, delete the output and reprocess;
- nothing else is written: no new recipe, and the recipe itself isn't changed;
- a changed definition (SHA-256), an unknown key, `proposal_number` (ICAT folders) or a
  published upload: the entry says `failed` and why;
- answers in a recipe (and in the `.nxs`) are visible to whoever can see the upload.

Recipes are parsed after the upload's other entries (`execution_order` 1), once per processing.

The conversion runs in NOMAD's worker: very large folders take as long as with `nxc`.

## Install in a NOMAD Oasis

Add it to the `plugins` table of the distribution's `pyproject.toml`:

```toml
[project.optional-dependencies]
plugins = [
  "nomad-nexuscreator>=0.2,<0.3",
]
```

(from PyPI; or from this repository, `"nomad-nexuscreator @ git+https://codebase.helmholtz.cloud/hzb/research_data_management/hzb-nexus-suite/nomad-nexuscreator.git@v0.2.1"`),
then `uv lock` and rebuild the image. `/api/v1/info` then lists four entry points of
`nomad_nexuscreator`: the two parsers, the schema package and the app.

It needs NOMAD 2.0 (Python 3.11+) and installs `nexuscreator[validator]` (2.2 or later) from PyPI.

Options (`nomad.yaml`, `plugins.entry_points.options."nomad_nexuscreator.parsers:parser_entry_point"`):

| Option | Default | Meaning |
|---|---|---|
| `run_validation` | `true` | validate each file with NeXusValidator |
| `profile` | NeXusValidator's (`niac+hzb`) | validation profile |
| `max_findings` | `100` | findings kept in the entry |
| `claim_all_nexuscreator_files` | only without pynxtools | also take NeXusCreator files without HZB definitions |

Recipe parser (`plugins.entry_points.options."nomad_nexuscreator.parsers:recipe_parser_entry_point"`):

| Option | Default | Meaning |
|---|---|---|
| `run_conversion` | `true` | run recipes; `false`: recipes only get an entry |
| `max_log_lines` | `200` | lines of NeXusCreator's output kept in the entry |

## Development

```sh
uv venv -p 3.12 .venv
uv pip install -p .venv/bin/python --extra-index-url https://gitlab.mpcdf.mpg.de/api/v4/projects/2187/packages/pypi/simple \
    "nomad-lab[parsing]>=2.0,<3" -e ".[dev]"
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests
```

Parse one file as an Oasis would, without one:

```sh
.venv/bin/nomad parse tests/data/operando_eis.nxs --show-archive
```

`tests/data/operando_eis.nxs` was written by NeXusCreator 2.1.0 from its own sample data (see
`tests/parsers/test_parser.py`); `tests/data/recipe/` is an upload with a recipe, two EIS sweeps
and their definition (see `tests/parsers/test_recipe_parser.py`). Try it on a copy, since it
writes `eis.nxs` next to the recipe:

```sh
cp -r tests/data/recipe /tmp/upload && .venv/bin/nomad parse /tmp/upload/eis.nxc.yaml --show-archive
```

## Next

The NORTH tools (NeXusCreator, NeXusVisualizer, NeXusValidator) will join this plugin; see the
HZB NeXus Suite plans.

## License

Apache License 2.0, see `LICENSE` and `NOTICE`. Generated from FAIRmat-NFDI's
[cookiecutter-nomad-plugin](https://github.com/FAIRmat-NFDI/cookiecutter-nomad-plugin).
