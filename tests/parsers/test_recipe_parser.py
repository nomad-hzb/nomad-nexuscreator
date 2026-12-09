"""The recipe parser: an uploaded `*.nxc.yaml` converts its raw data in NOMAD.

`tests/data/recipe/` is an upload as a user would make it: two Gamry EIS sweeps of
NeXusCreator's `data/batteries/operando_eis/` in `raw/`, the definition NeXusCreator generated
for them (`nxc -g eis.nxd -i raw/ -b operando_eis`) and a recipe that converts them into
`eis.nxs`, answering the definition's questions.
"""

import shutil
from pathlib import Path

import pytest
import yaml
from nomad import utils
from nomad.client import parse
from nomad.datamodel import EntryArchive, EntryMetadata
from nomad.datamodel.context import Context
from nomad.parsing.parsers import match_parser

from nomad_nexuscreator.parsers import recipe_parser_entry_point

RECIPE_DIR = Path(__file__).parents[1] / 'data' / 'recipe'
LOGGER = utils.get_logger(__name__)  # structlog, as NOMAD gives parsers


@pytest.fixture
def upload(tmp_path) -> Path:
    """A copy of the upload's raw folder (the recipe writes into it)."""
    root = tmp_path / 'raw_upload'
    shutil.copytree(RECIPE_DIR, root)
    return root


def _edit(recipe: Path, **changes) -> None:
    content = yaml.safe_load(recipe.read_text())
    for key, value in changes.items():
        content[key] = value
    recipe.write_text(yaml.safe_dump(content))


class UploadContext(Context):
    """What the parser uses of NOMAD's ServerContext: the raw folder and the reprocessing."""

    def __init__(self, root: Path, published: bool = False):
        super().__init__()
        self.root = root
        self.upload_files = object()
        self.upload = type('Upload', (), {'published': published})()
        self.processed: list[str] = []

    def raw_path(self) -> str:
        return str(self.root)

    def process_updated_raw_file(self, path, allow_modify=False):
        assert allow_modify and (self.root / path).is_file()
        self.processed.append(path)


def _parse_in_upload(recipe: Path, context: UploadContext, **options):
    parser = recipe_parser_entry_point.load()
    for key, value in options.items():
        setattr(parser, key, value)
    archive = EntryArchive(m_context=context, metadata=EntryMetadata())
    parser.parse(str(recipe), archive, LOGGER)
    return archive.data


def test_nomad_picks_the_recipe_parser():
    parser, _ = match_parser(str(RECIPE_DIR / 'eis.nxc.yaml'))
    assert parser.name == 'nomad_nexuscreator.parsers:recipe_parser_entry_point'


def test_recipes_run_after_the_nexus_files_they_write():
    # one level above the NeXus parser: NOMAD runs recipes once, after the upload's other
    # entries, and processes the .nxs a recipe writes right away (level 0 <= 1)
    from nomad_nexuscreator.parsers import parser_entry_point

    assert recipe_parser_entry_point.load().level > parser_entry_point.load().level


def test_other_yaml_files_are_not_recipes(tmp_path):
    other = tmp_path / 'notes.nxc.yaml'
    other.write_text('title: not a recipe\n')
    parser, _ = match_parser(str(other))
    assert parser is None or parser.name != (
        'nomad_nexuscreator.parsers:recipe_parser_entry_point'
    )


def test_a_recipe_converts_and_its_nxs_is_a_nexuscreator_entry(upload):
    data = parse(str(upload / 'eis.nxc.yaml'))[0].data

    assert data.status == 'converted', (data.message, data.log)
    assert data.outputs == ['eis.nxs'] and (upload / 'eis.nxs').is_file()
    assert data.beamline == 'operando_eis' and data.options == [
        'timezone: Europe/Berlin'
    ]
    assert {(a.question, a.answer) for a in data.answers} == {
        ('Sample name', 'cell-03'),
        ('User name', ''),
    }
    assert data.nexuscreator_version and str(upload) not in data.log
    # only the output: no recipe or other file nobody asked for
    assert sorted(p.name for p in upload.iterdir()) == [
        'eis.nxc.yaml',
        'eis.nxd',
        'eis.nxs',
        'raw',
    ]

    # the output is NOMAD's next entry, with the answers in it
    parser, _ = match_parser(str(upload / 'eis.nxs'))
    assert parser.name == 'nomad_nexuscreator.parsers:parser_entry_point'
    nexus = parse(str(upload / 'eis.nxs'))[0].data
    assert 'NXeis' in nexus.application_definitions
    assert nexus.validation.status == 'valid'
    assert {e.sample_name for e in nexus.entries if e.sample_name} == {'cell-03'}


def test_in_an_upload_nomad_processes_the_output(upload):
    context = UploadContext(upload)
    data = _parse_in_upload(upload / 'eis.nxc.yaml', context)
    assert data.status == 'converted' and context.processed == ['eis.nxs']


def test_an_output_in_the_upload_is_not_converted_again(upload):
    parse(str(upload / 'eis.nxc.yaml'))
    written = (upload / 'eis.nxs').stat().st_mtime_ns

    context = UploadContext(upload)
    data = _parse_in_upload(upload / 'eis.nxc.yaml', context)
    assert data.status == 'already_converted' and data.outputs == ['eis.nxs']
    assert (upload / 'eis.nxs').stat().st_mtime_ns == written
    assert context.processed == []  # NOMAD found it already, as any uploaded file


def test_paths_cannot_leave_the_upload(upload):
    _edit(upload / 'eis.nxc.yaml', output={'path': '../elsewhere.nxs'})
    data = _parse_in_upload(upload / 'eis.nxc.yaml', UploadContext(upload))
    assert data.status == 'failed' and 'leaves' in data.message
    assert not (upload.parent / 'elsewhere.nxs').exists()


def test_a_changed_definition_is_refused(upload):
    with open(upload / 'eis.nxd', 'a') as f:
        f.write('\n')
    data = parse(str(upload / 'eis.nxc.yaml'))[0].data
    assert data.status == 'failed' and 'changed' in data.message
    assert not (upload / 'eis.nxs').exists()


def test_icat_folders_are_refused(upload):
    content = yaml.safe_load((upload / 'eis.nxc.yaml').read_text())
    content['options']['proposal_number'] = '12345'
    (upload / 'eis.nxc.yaml').write_text(yaml.safe_dump(content))
    data = parse(str(upload / 'eis.nxc.yaml'))[0].data
    assert data.status == 'failed' and 'ICAT' in data.message


def test_a_broken_recipe_still_gets_an_entry(upload):
    (upload / 'eis.nxc.yaml').write_text('nexuscreator_recipe: 1\nsurprise: true\n')
    data = parse(str(upload / 'eis.nxc.yaml'))[0].data
    assert data.status == 'failed' and 'surprise' in data.message


def test_conversion_can_be_switched_off(upload):
    data = _parse_in_upload(
        upload / 'eis.nxc.yaml', UploadContext(upload), run_conversion=False
    )
    assert data.status == 'not_run' and not (upload / 'eis.nxs').exists()


def test_nothing_is_written_into_a_published_upload(upload):
    context = UploadContext(upload, published=True)
    data = _parse_in_upload(upload / 'eis.nxc.yaml', context)
    assert data.status == 'failed' and 'published' in data.message
    assert not (upload / 'eis.nxs').exists()
