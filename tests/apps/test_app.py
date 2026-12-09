"""The app: every custom quantity it shows or filters by exists in the schema and is searchable."""

import re

from nomad_nexuscreator.apps import SCHEMA, app_entry_point
from nomad_nexuscreator.schema_packages.schema_package import NeXusCreatorFile


def _custom_quantities(app) -> set[str]:
    """Every `data.x#SCHEMA` the app refers to, as its path below data."""
    text = app.model_dump_json()
    return set(re.findall(rf'data\.([\w.\[\]*]+)#{re.escape(SCHEMA)}', text))


def _definition(path: str):
    """The quantity definition at `path` (a.b[*].c) below NeXusCreatorFile."""
    section = NeXusCreatorFile.m_def
    *subsections, name = path.replace('[*]', '').split('.')
    for sub in subsections:
        section = section.all_sub_sections[sub].sub_section
    return section.all_quantities[name]


def test_the_app_refers_to_scalar_quantities_of_the_schema():
    paths = _custom_quantities(app_entry_point.app)
    assert {'entries[*].definition', 'entries.definition', 'validation.status'} <= paths
    for path in paths:
        quantity = _definition(path)  # KeyError: a quantity the schema doesn't have
        # NOMAD only searches scalar quantities of custom schemas
        assert not quantity.shape, f'{path} is not scalar: NOMAD would not search it'


def test_the_app_shows_only_this_plugins_files():
    app = app_entry_point.app
    assert app.filters_locked == {'section_defs.definition_qualified_name': [SCHEMA]}
    assert app.search_quantities.include == [f'*#{SCHEMA}']
