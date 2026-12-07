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
