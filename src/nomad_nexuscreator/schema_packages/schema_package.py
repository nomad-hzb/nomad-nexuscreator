"""What NOMAD keeps of a NeXus file written by NeXusCreator: the file, its entries and
NeXusValidator's verdict.

The file itself stays in the upload; NOMAD's viewers and NORTH tools open it from there.
"""

from nomad.datamodel.data import ArchiveSection, EntryData
from nomad.metainfo import Datetime, Quantity, SchemaPackage, SubSection

m_package = SchemaPackage(name='nomad_nexuscreator')


class NeXusEntry(ArchiveSection):
    """One root NXentry of the file."""

    name = Quantity(type=str, description='Name of the NXentry group.')
    definition = Quantity(
        type=str,
        description='Application definition the entry declares (`definition`).',
    )
    title = Quantity(type=str)
    start_time = Quantity(type=Datetime)
    end_time = Quantity(type=Datetime)
    sample_name = Quantity(type=str, description='`sample/name` of the entry.')


class Finding(ArchiveSection):
    """One finding of NeXusValidator."""

    severity = Quantity(type=str, description='error, warning or info.')
    code = Quantity(type=str, description='Rule code, e.g. NXV201.')
    path = Quantity(type=str, description='Path in the file.')
    message = Quantity(type=str)


class Validation(ArchiveSection):
    """NeXusValidator's verdict on the whole file.

    Two verdicts with the same fingerprint used the same validator and the same definitions.
    """

    status = Quantity(
        type=str, description='valid, invalid or unknown (not validated).'
    )
    engine = Quantity(type=str)
    engine_version = Quantity(type=str)
    profile = Quantity(type=str, description='Validation profile id, e.g. niac+hzb.')
    profile_label = Quantity(type=str)
    standard_profile = Quantity(type=bool)
    fingerprint = Quantity(type=str)
    definition_trees = Quantity(
        type=str,
        shape=['*'],
        description='Each definitions tree with its version and commit.',
    )
    errors = Quantity(type=int)
    warnings = Quantity(type=int)
    infos = Quantity(type=int)
    findings_total = Quantity(
        type=int, description='All findings, of which `findings` holds the first.'
    )
    findings = SubSection(section_def=Finding, repeats=True)


class NeXusCreatorFile(EntryData):
    """A NeXus file written by NeXusCreator, or one that declares HZB's definitions."""

    file_name = Quantity(type=str)
    creator = Quantity(
        type=str, description='Root `@creator` (NeXusCreator for its files).'
    )
    creator_version = Quantity(type=str, description='Root `@creator_version`.')
    file_time = Quantity(type=Datetime)
    default_entry = Quantity(type=str, description='Root `@default`.')
    n_entries = Quantity(type=int)
    # not `definitions`: NOMAD reserves that name for an entry's own schemas
    application_definitions = Quantity(
        type=str,
        shape=['*'],
        description='Application definitions the entries declare.',
    )
    entries = SubSection(section_def=NeXusEntry, repeats=True)
    validation = SubSection(section_def=Validation)


m_package.__init_metainfo__()
