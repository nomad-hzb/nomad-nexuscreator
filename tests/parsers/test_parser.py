"""The NeXusCreator parser in NOMAD: which files it takes, and what the entry holds.

`tests/data/operando_eis.nxs` was written by NeXusCreator 2.1.0 (PyPI) from the six Gamry
files of NeXusCreator's `data/batteries/operando_eis/`:
`nxc -g def.nxd -i in/ -b operando_eis`, then
`nxc -n def.nxd -i in/ -b operando_eis -o operando_eis.nxs --timezone Europe/Berlin`.
Six NXeis entries and one NXeis_operando summary entry.
"""

import logging
from pathlib import Path

import h5py
import pytest
from nexusvalidator import validate_file
from nomad.client import normalize_all, parse
from nomad.datamodel import EntryArchive, EntryMetadata
from nomad.parsing.parsers import match_parser

from nomad_nexuscreator.parsers import parser as parser_module
from nomad_nexuscreator.parsers import parser_entry_point

EIS_FILE = Path(__file__).parents[1] / 'data' / 'operando_eis.nxs'
EIS_ENTRIES = 7  # six NXeis sweeps and the NXeis_operando summary
MIME = 'application/x-hdf5'


def _nexus_file(path: Path, definition: str, creator: str | None = None) -> Path:
    with h5py.File(path, 'w') as f:
        f.attrs['NX_class'] = 'NXroot'
        if creator:
            f.attrs['creator'] = creator
        entry = f.create_group('entry')
        entry.attrs['NX_class'] = 'NXentry'
        entry['definition'] = definition
    return path


def _claims(path: Path, **options) -> bool:
    parser = parser_entry_point.load()
    for key, value in options.items():
        setattr(parser, key, value)
    return bool(parser.is_mainfile(str(path), MIME, b'', None))


def test_nomad_picks_this_parser_for_an_eis_file():
    parser, _ = match_parser(str(EIS_FILE))
    # NOMAD names a plugin's parser after its entry point
    assert (
        parser is not None
        and parser.name == 'nomad_nexuscreator.parsers:parser_entry_point'
    )


def test_entry_of_an_eis_file():
    archive = parse(str(EIS_FILE))[0]
    normalize_all(archive)
    data = archive.data

    assert data.creator == 'NeXusCreator' and data.creator_version == '2.1.0'
    assert data.n_entries == EIS_ENTRIES and len(data.entries) == EIS_ENTRIES
    assert list(data.application_definitions) == ['NXeis', 'NXeis_operando']
    assert data.default_entry == 'operando_20240618'
    first = data.entries[0]
    assert first.definition == 'NXeis' and first.start_time is not None


def test_verdict_is_nexusvalidators_own():
    validation = parse(str(EIS_FILE))[0].data.validation
    report = validate_file(str(EIS_FILE)).to_dict()

    assert validation.status == ('valid' if report['valid'] else 'invalid')
    assert validation.profile == report['profile']['id'] == 'niac+hzb'
    assert validation.fingerprint == report['profile']['fingerprint']
    assert validation.errors == report['counts']['error']
    assert validation.findings_total == len(report['findings'])
    assert len(validation.findings) == min(100, len(report['findings']))
    # versions and commits, never the server's paths
    assert validation.definition_trees and not any(
        '/' in t for t in validation.definition_trees
    )


def test_hzb_definition_is_claimed_whoever_wrote_the_file(tmp_path):
    assert _claims(_nexus_file(tmp_path / 'other.nxs', 'NXeis'))


def test_foreign_nexus_file_is_left_to_other_parsers(tmp_path):
    assert not _claims(_nexus_file(tmp_path / 'other.nxs', 'NXxas'))


def test_plain_hdf5_and_other_names_are_not_claimed(tmp_path):
    plain = tmp_path / 'plain.h5'
    with h5py.File(plain, 'w') as f:
        f['x'] = [1, 2, 3]
    assert not _claims(plain)
    text = tmp_path / 'notes.txt'
    text.write_text('NXeis')
    assert not parser_entry_point.load().is_mainfile(
        str(text), 'text/plain', b'NXeis', 'NXeis'
    )


@pytest.mark.parametrize(
    ('pynxtools', 'option', 'claimed'),
    [
        (
            False,
            None,
            True,
        ),  # no NeXus parser in this Oasis: take every NeXusCreator file
        (True, None, False),  # pynxtools reads the definitions it knows
        (True, True, True),
        (False, False, False),
    ],
)
def test_nexuscreator_file_without_hzb_definition(
    tmp_path, monkeypatch, pynxtools, option, claimed
):
    monkeypatch.setattr(parser_module, 'pynxtools_installed', lambda: pynxtools)
    path = _nexus_file(tmp_path / 'xas.nxs', 'NXxas', creator='NeXusCreator')
    assert _claims(path, claim_all_nexuscreator_files=option) is claimed


def test_without_validation_there_is_no_verdict():
    parser = parser_entry_point.load()
    parser.run_validation = False
    archive = EntryArchive(metadata=EntryMetadata())
    parser.parse(str(EIS_FILE), archive, logging.getLogger())
    assert archive.data.validation is None and archive.data.n_entries == EIS_ENTRIES


def test_a_validator_failure_still_gives_the_entry(monkeypatch):
    import nexuscreator.validation

    def broken(*args, **kwargs):
        raise RuntimeError('validator broke')

    monkeypatch.setattr(nexuscreator.validation, 'check_nexus_file', broken)
    archive = EntryArchive(metadata=EntryMetadata())
    parser_entry_point.load().parse(str(EIS_FILE), archive, logging.getLogger())
    assert (
        archive.data.validation.status == 'unknown'
        and archive.data.n_entries == EIS_ENTRIES
    )


def test_empty_fields_are_left_empty(tmp_path):
    # an unanswered ?"Sample name" leaves sample/name empty: no '' to filter by in NOMAD
    path = _nexus_file(tmp_path / 'empty.nxs', 'NXeis', creator='NeXusCreator')
    with h5py.File(path, 'a') as f:
        sample = f['entry'].create_group('sample')
        sample.attrs['NX_class'] = 'NXsample'
        sample['name'] = ''
    [entry] = parser_module.read_file_summary(str(path))['entries']
    assert entry['sample_name'] is None and entry['definition'] == 'NXeis'
