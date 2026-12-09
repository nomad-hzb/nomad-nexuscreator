"""What NOMAD keeps of a NeXus file written by NeXusCreator (the file, its entries and
NeXusValidator's verdict) and of a conversion recipe (`*.nxc.yaml`) it ran.

The files themselves stay in the upload; NOMAD's viewers and NORTH tools open them from there.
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


class RecipeAnswer(ArchiveSection):
    """The answer a recipe gives to one `?"..."` question of its definition."""

    question = Quantity(type=str)
    answer = Quantity(type=str)


class NeXusCreatorRecipe(EntryData):
    """A NeXusCreator conversion recipe (`*.nxc.yaml`), and what running it in NOMAD gave.

    The recipe's paths are relative to it and can't leave the upload. Its output is written
    next to it in the upload, and NOMAD then processes that file as an entry of its own.
    """

    file_name = Quantity(type=str)
    description = Quantity(type=str, description="The recipe's `description`.")
    status = Quantity(
        type=str,
        description=(
            'converted (this processing wrote the output), already_converted (the output '
            'was in the upload, so nothing was written), not_run (conversion switched off '
            'in this NOMAD) or failed (see `message` and `log`).'
        ),
    )
    message = Quantity(type=str)
    nexuscreator_version = Quantity(
        type=str, description='NeXusCreator version that ran the conversion here.'
    )
    recorded_nexuscreator_version = Quantity(
        type=str,
        description="NeXusCreator version of the recipe's `result`, if it has one.",
    )
    input_path = Quantity(type=str, description='Input file or folder (`input.path`).')
    definition_file = Quantity(
        type=str, description='The `.nxd`/`.yaml` definition (`definition.file`).'
    )
    auto_definition = Quantity(
        type=bool,
        description='Definition generated from the input (`definition.auto`).',
    )
    output_path = Quantity(type=str, description='`output.path`.')
    beamline = Quantity(type=str, description='`options.beamline_name`.')
    options = Quantity(
        type=str,
        shape=['*'],
        description="The recipe's other options, as `key: value`.",
    )
    answers = SubSection(section_def=RecipeAnswer, repeats=True)
    outputs = Quantity(
        type=str,
        shape=['*'],
        description='Files the conversion wrote (or found), relative to the upload.',
    )
    log = Quantity(type=str, description="The end of NeXusCreator's output.")


m_package.__init_metainfo__()
