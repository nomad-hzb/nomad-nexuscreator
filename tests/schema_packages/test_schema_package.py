from nomad_nexuscreator.schema_packages import schema_package_entry_point
from nomad_nexuscreator.schema_packages.schema_package import (
    NeXusCreatorFile,
    NeXusEntry,
    Validation,
)


def test_package_loads():
    package = schema_package_entry_point.load()
    names = {section.name for section in package.section_definitions}
    assert {'NeXusCreatorFile', 'NeXusEntry', 'Validation', 'Finding'} <= names


def test_entry_round_trips_through_a_dict():
    data = NeXusCreatorFile(
        file_name='f.nxs',
        creator='NeXusCreator',
        n_entries=1,
        application_definitions=['NXeis'],
    )
    data.entries.append(NeXusEntry(name='entry', definition='NXeis'))
    data.validation = Validation(status='valid', fingerprint='d4d6674ab0f7')

    copy = NeXusCreatorFile.m_from_dict(data.m_to_dict())
    assert copy.entries[0].definition == 'NXeis'
    assert copy.validation.fingerprint == 'd4d6674ab0f7'
    assert list(copy.application_definitions) == ['NXeis']
