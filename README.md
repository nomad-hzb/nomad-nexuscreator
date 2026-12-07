# nomad-nexuscreator

NeXusCreator in [NOMAD](https://nomad-lab.eu): a NOMAD plugin that turns the NeXus files written by
[NeXusCreator](https://codebase.helmholtz.cloud/hzb/research_data_management/hzb-nexus-suite/nexuscreator)
into NOMAD entries, with [NeXusValidator](https://codebase.helmholtz.cloud/hzb/research_data_management/hzb-nexus-suite/nexusvalidator)'s
verdict on each file. Part of the HZB NeXus Suite.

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

## Install in a NOMAD Oasis

Add it to the `plugins` table of the distribution's `pyproject.toml`:

```toml
[project.optional-dependencies]
plugins = [
  "nomad-nexuscreator @ git+https://codebase.helmholtz.cloud/hzb/research_data_management/hzb-nexus-suite/nomad-nexuscreator.git@v0.1.0",
]
```

It needs NOMAD 2.0 (Python 3.11+) and installs `nexuscreator[validator]` from PyPI.

Options (`nomad.yaml`, `plugins.entry_points.options."nomad_nexuscreator.parsers:parser_entry_point"`):

| Option | Default | Meaning |
|---|---|---|
| `run_validation` | `true` | validate each file with NeXusValidator |
| `profile` | NeXusValidator's (`niac+hzb`) | validation profile |
| `max_findings` | `100` | findings kept in the entry |
| `claim_all_nexuscreator_files` | only without pynxtools | also take NeXusCreator files without HZB definitions |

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
`tests/parsers/test_parser.py`).

## Next

The NORTH tools (NeXusCreator, NeXusVisualizer, NeXusValidator) and a conversion recipe
(`*.nxc.yaml`) will join this plugin; see the HZB NeXus Suite plans.

## License

Apache License 2.0, see `LICENSE` and `NOTICE`. Generated from FAIRmat-NFDI's
[cookiecutter-nomad-plugin](https://github.com/FAIRmat-NFDI/cookiecutter-nomad-plugin).
