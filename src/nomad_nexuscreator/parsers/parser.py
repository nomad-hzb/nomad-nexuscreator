"""NOMAD parser for NeXus files written by NeXusCreator, with NeXusValidator's verdict.

Which files it takes (`claims`):
- any NeXus file with an entry that declares one of HZB's definitions (`NXeis`,
  `NXeis_operando`, ...: the hzb-nexus-definitions release bundled with NeXusValidator),
  which pynxtools' NeXus parser doesn't know;
- any other file NeXusCreator wrote (root `@creator`), unless pynxtools is installed, whose
  NeXus parser then reads it with the definitions it knows. `claim_all_nexuscreator_files`
  overrides that choice.
"""

from __future__ import annotations

import importlib.util
import os
from datetime import datetime
from functools import lru_cache
from typing import TYPE_CHECKING

import numpy as np
from nomad.parsing.parser import MatchingParser

if TYPE_CHECKING:
    from nomad.datamodel.datamodel import EntryArchive
    from structlog.stdlib import BoundLogger

CREATOR = 'NeXusCreator'


@lru_cache(maxsize=1)
def hzb_definition_names() -> frozenset[str]:
    """Names of HZB's definitions, from the release NeXusValidator bundles."""
    from nexusvalidator.definitions import hzb_definitions

    return frozenset(
        p.name.removesuffix('.nxdl.xml') for p in hzb_definitions().rglob('*.nxdl.xml')
    )


def pynxtools_installed() -> bool:
    return importlib.util.find_spec('pynxtools') is not None


def _text(value) -> str | None:
    """An HDF5 attribute or scalar dataset value as text (None for arrays of several values,
    and for empty text: an unanswered question leaves an empty field, not a value to filter by)."""
    if value is None:
        return None
    if isinstance(value, np.ndarray):
        if value.size != 1:
            return None
        value = value.reshape(-1)[0]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, bytes):
        value = value.decode('utf-8', 'replace')
    text = str(value)
    return text if text.strip() else None


def _dataset_text(group, name: str) -> str | None:
    obj = group.get(name)
    if obj is None or not hasattr(obj, 'shape'):
        return None
    try:
        return _text(obj[()])
    except Exception:
        return None


def _datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    except ValueError:
        return None


def read_file_summary(path: str) -> dict:
    """Root attributes and the root NXentries of a NeXus file (h5py, no validation)."""
    import h5py

    with h5py.File(path, 'r') as f:
        attrs = {
            k: _text(f.attrs.get(k))
            for k in ('creator', 'creator_version', 'file_time', 'default')
        }
        entries = []
        for name, obj in f.items():
            if (
                not isinstance(obj, h5py.Group)
                or _text(obj.attrs.get('NX_class')) != 'NXentry'
            ):
                continue
            sample = obj.get('sample')
            entries.append(
                {
                    'name': name,
                    'definition': _dataset_text(obj, 'definition'),
                    'title': _dataset_text(obj, 'title'),
                    'start_time': _dataset_text(obj, 'start_time'),
                    'end_time': _dataset_text(obj, 'end_time'),
                    'sample_name': _dataset_text(sample, 'name')
                    if isinstance(sample, h5py.Group)
                    else None,
                }
            )
    return {**attrs, 'entries': entries}


def claims(summary: dict, claim_all_nexuscreator_files: bool | None = None) -> bool:
    """Whether this parser takes the file (see the module docstring)."""
    definitions = {e['definition'] for e in summary['entries'] if e['definition']}
    if definitions & hzb_definition_names():
        return True
    if summary.get('creator') != CREATOR:
        return False
    if claim_all_nexuscreator_files is None:
        return not pynxtools_installed()
    return claim_all_nexuscreator_files


class NeXusCreatorParser(MatchingParser):
    def __init__(
        self,
        run_validation: bool = True,
        profile: str | None = None,
        max_findings: int = 100,
        claim_all_nexuscreator_files: bool | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.run_validation = run_validation
        self.profile = profile
        self.max_findings = max_findings
        self.claim_all_nexuscreator_files = claim_all_nexuscreator_files

    def is_mainfile(self, filename, mime, buffer, decoded_buffer, compression=None):
        if not super().is_mainfile(filename, mime, buffer, decoded_buffer, compression):
            return False
        try:
            return claims(
                read_file_summary(filename), self.claim_all_nexuscreator_files
            )
        except Exception:
            return False

    def parse(
        self,
        mainfile: str,
        archive: EntryArchive,
        logger: BoundLogger,
        child_archives: dict[str, EntryArchive] | None = None,
    ) -> None:
        from nomad_nexuscreator.schema_packages.schema_package import (
            NeXusCreatorFile,
            NeXusEntry,
        )

        summary = read_file_summary(mainfile)
        definitions = sorted(
            {e['definition'] for e in summary['entries'] if e['definition']}
        )
        data = NeXusCreatorFile(
            file_name=os.path.basename(mainfile),
            creator=summary['creator'],
            creator_version=summary['creator_version'],
            file_time=_datetime(summary['file_time']),
            default_entry=summary['default'],
            n_entries=len(summary['entries']),
            application_definitions=definitions,
        )
        for e in summary['entries']:
            data.entries.append(
                NeXusEntry(
                    name=e['name'],
                    definition=e['definition'],
                    title=e['title'],
                    start_time=_datetime(e['start_time']),
                    end_time=_datetime(e['end_time']),
                    sample_name=e['sample_name'],
                )
            )
        if self.run_validation:
            data.validation = self._validation(mainfile, logger)
        archive.data = data
        if archive.metadata is not None:
            archive.metadata.entry_name = os.path.basename(mainfile)

    def _validation(self, mainfile: str, logger: BoundLogger):
        """NeXusValidator's verdict, through NeXusCreator's API (`check_nexus_file`)."""
        from nexuscreator.validation import check_nexus_file

        from nomad_nexuscreator.schema_packages.schema_package import (
            Finding,
            Validation,
        )

        try:
            result = check_nexus_file(
                mainfile, full_report=True, profile=self.profile, compare=False
            )
        except Exception as exc:  # a file the validator can't read still gets its entry
            logger.warning('NeXusValidator failed', exc_info=exc)
            return Validation(status='unknown')
        appdefs = result.get('application_definitions') or {}
        profile = appdefs.get('profile') or {}
        counts = appdefs.get('counts') or {}
        findings = ((appdefs.get('report') or {}).get('findings')) or []
        validation = Validation(
            status=result.get('status'),
            engine=appdefs.get('engine'),
            engine_version=appdefs.get('engine_version'),
            profile=profile.get('id'),
            profile_label=profile.get('label'),
            standard_profile=profile.get('standard'),
            fingerprint=profile.get('fingerprint'),
            # label, version and commit only: `definitions` also holds server paths
            definition_trees=[
                f'{t.get("label")} {t.get("version") or ""} ({str(t.get("commit") or "?")[:8]})'.replace(
                    '  ', ' '
                )
                for t in profile.get('trees') or []
            ],
            errors=counts.get('error'),
            warnings=counts.get('warning'),
            infos=counts.get('info'),
            findings_total=len(findings),
        )
        for finding in findings[: self.max_findings]:
            validation.findings.append(
                Finding(
                    severity=finding.get('severity'),
                    code=finding.get('code'),
                    path=finding.get('path'),
                    message=finding.get('message'),
                )
            )
        if not appdefs.get('available', True):
            validation.status = 'unknown'
        return validation
