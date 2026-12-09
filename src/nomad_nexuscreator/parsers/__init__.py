from nomad.config.models.plugins import ParserEntryPoint
from pydantic import Field


class NeXusCreatorParserEntryPoint(ParserEntryPoint):
    run_validation: bool = Field(
        True, description='Validate each file with NeXusValidator and keep its verdict.'
    )
    profile: str | None = Field(
        None,
        description="NeXusValidator profile (niac+hzb, fairmat); default: NeXusValidator's (niac+hzb).",
    )
    max_findings: int = Field(
        100, description='How many findings to keep in the entry.'
    )
    claim_all_nexuscreator_files: bool | None = Field(
        None,
        description=(
            'Also take NeXusCreator files without HZB definitions. Default: only when pynxtools '
            "(NOMAD's NeXus parser) isn't installed."
        ),
    )

    def load(self):
        from nomad_nexuscreator.parsers.parser import NeXusCreatorParser

        return NeXusCreatorParser(**self.model_dump())


parser_entry_point = NeXusCreatorParserEntryPoint(
    name='NeXusCreator',
    aliases=['parsers/nexuscreator'],
    description=(
        'NeXus files written by NeXusCreator, and files that declare HZB definitions '
        "(NXeis, NXeis_operando), with NeXusValidator's verdict."
    ),
    mainfile_name_re=r'.*\.(nxs|nx5|h5|hdf5|nexus)$',
    mainfile_mime_re=r'application/x-hdf.*',
    # before pynxtools' NeXus parser, which would otherwise fail on NXeis
    matching_order=-1,
)


class NeXusCreatorRecipeParserEntryPoint(ParserEntryPoint):
    run_conversion: bool = Field(
        True,
        description=(
            'Run uploaded recipes (*.nxc.yaml) and write their output into the upload. '
            'Off: recipes only get an entry.'
        ),
    )
    max_log_lines: int = Field(
        200, description="How many lines of NeXusCreator's output to keep in the entry."
    )

    def load(self):
        from nomad_nexuscreator.parsers.recipe_parser import NeXusCreatorRecipeParser

        return NeXusCreatorRecipeParser(**self.model_dump())


recipe_parser_entry_point = NeXusCreatorRecipeParserEntryPoint(
    name='NeXusCreator recipe',
    aliases=['parsers/nexuscreator-recipe'],
    description=(
        'NeXusCreator conversion recipes (*.nxc.yaml): converts the raw data of the upload '
        'with NeXusCreator and has NOMAD process the NeXus file it writes.'
    ),
    mainfile_name_re=r'.*\.nxc\.yaml$',
    mainfile_contents_re=r'nexuscreator_recipe\s*:',
    # after the upload's other entries, and once: NOMAD 2.0's upload workflow parses level-0
    # entries twice (`next_parser_level or min_level` takes level 0 for none), and the second
    # pass would find the recipe's own output and report `already_converted`
    execution_order=1,
)
