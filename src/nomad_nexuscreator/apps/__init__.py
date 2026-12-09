"""NOMAD app: search the NeXus files this plugin's parser took, by definition, sample and verdict.

Only scalar quantities of a custom schema are searchable in NOMAD (`application_definitions`, a
list, isn't): a file's definitions are searched through its entries (`data.entries.definition`).
Quantities of repeated sections are `data.entries.x` in filters and `data.entries[*].x` in columns.
"""

from nomad.config.models.plugins import AppEntryPoint
from nomad.config.models.ui import (
    App,
    Axis,
    Column,
    Dashboard,
    Layout,
    Menu,
    MenuItemHistogram,
    MenuItemTerms,
    SearchQuantities,
    WidgetHistogram,
    WidgetTerms,
)

SCHEMA = 'nomad_nexuscreator.schema_packages.schema_package.NeXusCreatorFile'


def q(path: str) -> str:
    """A search quantity of NeXusCreatorFile (`data.` + path)."""
    return f'data.{path}#{SCHEMA}'


def _layout(x: int, y: int, w: int, h: int) -> dict[str, Layout]:
    """The same place at every width NOMAD's dashboard knows."""
    return {
        size: Layout(x=x, y=y, w=w, h=h, minW=3, minH=3)
        for size in ('sm', 'md', 'lg', 'xl', 'xxl')
    }


app_entry_point = AppEntryPoint(
    name='HZB NeXus files',
    description=(
        "NeXus files of NeXusCreator and HZB's definitions (NXeis, ...), with "
        "NeXusValidator's verdict."
    ),
    app=App(
        label='HZB NeXus files',
        path='hzb-nexus-files',
        category='Experiment',
        description=(
            'NeXus files written by NeXusCreator or declaring HZB definitions, '
            "with NeXusValidator's verdict"
        ),
        readme=(
            'The NeXus files that the **nomad-nexuscreator** plugin took: files written by '
            "NeXusCreator and files that declare one of HZB's application definitions "
            "(`NXeis`, `NXeis_operando`). Each one carries **NeXusValidator**'s verdict: "
            'status, profile, fingerprint, counts and the first findings.\n\n'
            'Filter by application definition, sample, validation status or rule code; '
            'two files with the same fingerprint were validated by the same validator '
            'against the same definitions.'
        ),
        search_quantities=SearchQuantities(include=[f'*#{SCHEMA}']),
        filters_locked={'section_defs.definition_qualified_name': [SCHEMA]},
        columns=[
            Column(quantity='entry_name', selected=True),
            Column(
                quantity=q('entries[*].definition'), label='Definitions', selected=True
            ),
            Column(
                quantity=q('entries[*].sample_name'), label='Samples', selected=True
            ),
            Column(quantity=q('validation.status'), label='Validation', selected=True),
            Column(quantity=q('validation.errors'), label='Errors', selected=True),
            Column(quantity=q('validation.warnings'), label='Warnings', selected=True),
            Column(quantity=q('validation.profile'), label='Profile'),
            Column(quantity=q('validation.fingerprint'), label='Fingerprint'),
            Column(quantity=q('n_entries'), label='NXentries'),
            Column(quantity=q('creator_version'), label='NeXusCreator'),
            Column(quantity=q('file_time'), label='File time'),
            Column(quantity='upload_name'),
            Column(quantity='authors.name', label='Authors'),
            Column(quantity='upload_create_time', label='Uploaded', selected=True),
        ],
        menu=Menu(
            items=[
                Menu(
                    title='Definitions and samples',
                    size='md',
                    items=[
                        MenuItemTerms(
                            search_quantity=q('entries.definition'),
                            title='Application definition',
                            show_input=False,
                        ),
                        MenuItemTerms(
                            search_quantity=q('entries.sample_name'),
                            title='Sample',
                        ),
                        MenuItemHistogram(
                            x=Axis(search_quantity=q('entries.start_time')),
                            title='Measured',
                        ),
                    ],
                ),
                Menu(
                    title='Validation',
                    size='md',
                    items=[
                        MenuItemTerms(
                            search_quantity=q('validation.status'),
                            title='Status',
                            show_input=False,
                        ),
                        MenuItemTerms(
                            search_quantity=q('validation.profile'),
                            title='Profile',
                            show_input=False,
                        ),
                        MenuItemHistogram(
                            x=Axis(search_quantity=q('validation.errors')),
                            title='Errors',
                        ),
                        MenuItemHistogram(
                            x=Axis(search_quantity=q('validation.warnings')),
                            title='Warnings',
                        ),
                        MenuItemTerms(
                            search_quantity=q('validation.findings.code'),
                            title='Rule (in the first findings)',
                        ),
                        MenuItemTerms(
                            search_quantity=q('validation.fingerprint'),
                            title='Fingerprint',
                        ),
                    ],
                ),
                Menu(
                    title='File',
                    size='md',
                    items=[
                        MenuItemTerms(
                            search_quantity=q('creator'),
                            title='Written by',
                            show_input=False,
                        ),
                        MenuItemTerms(
                            search_quantity=q('creator_version'),
                            title='NeXusCreator version',
                            show_input=False,
                        ),
                        MenuItemHistogram(
                            x=Axis(search_quantity='upload_create_time'),
                            title='Uploaded',
                        ),
                        MenuItemTerms(search_quantity='authors.name', title='Author'),
                    ],
                ),
            ],
        ),
        dashboard=Dashboard(
            widgets=[
                WidgetTerms(
                    search_quantity=q('entries.definition'),
                    title='Application definitions',
                    show_input=False,
                    scale='linear',
                    layout=_layout(0, 0, 4, 6),
                ),
                WidgetTerms(
                    search_quantity=q('validation.status'),
                    title='Validation status',
                    show_input=False,
                    scale='linear',
                    layout=_layout(4, 0, 4, 6),
                ),
                WidgetTerms(
                    search_quantity=q('validation.findings.code'),
                    title='Rules in the findings',
                    show_input=False,
                    scale='linear',
                    layout=_layout(8, 0, 4, 6),
                ),
                WidgetHistogram(
                    x=Axis(search_quantity=q('entries.start_time')),
                    title='Measurements over time',
                    show_input=False,
                    autorange=True,
                    n_bins=30,
                    scale='linear',
                    layout=_layout(0, 6, 12, 4),
                ),
            ]
        ),
    ),
)
