from nomad.config.models.plugins import SchemaPackageEntryPoint


class NeXusCreatorSchemaPackageEntryPoint(SchemaPackageEntryPoint):
    def load(self):
        from nomad_nexuscreator.schema_packages.schema_package import m_package

        return m_package


schema_package_entry_point = NeXusCreatorSchemaPackageEntryPoint(
    name='NeXusCreator',
    description='NeXus files written by NeXusCreator and NeXusValidator verdicts.',
)
