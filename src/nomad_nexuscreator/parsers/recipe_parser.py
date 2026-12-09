"""NOMAD parser for NeXusCreator conversion recipes (`*.nxc.yaml`): converting in NOMAD.

A recipe uploaded with its raw data and definition is run with NeXusCreator's API
(`nexuscreator.recipe.load`, then `NeXusCreator().execute_conversion`), so any parser and
beamline of NeXusCreator works. The output is written into the upload, next to the recipe as
the recipe says, and NOMAD is asked to process it (`process_updated_raw_file`): the `.nxs`
becomes an entry of its own, taken by this plugin's NeXus parser or by pynxtools.

Rules:
- the recipe's paths can't leave the upload (`recipe.load(confine_to=)`);
- a recipe whose output is already in the upload isn't run again (`already_converted`), so
  reprocessing an upload, or uploading a conversion together with its recipe, writes nothing.
  To convert again, delete the output and reprocess;
- nothing else is written: not the recipe's `result`, and no new recipe;
- ICAT folders (`proposal_number`) aren't for NOMAD: such a recipe is refused;
- in a published upload nothing can be written: a recipe without its output fails.
"""

from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
from typing import TYPE_CHECKING

import yaml
from nomad.parsing.parser import MatchingParser

if TYPE_CHECKING:
    from nomad.datamodel.datamodel import EntryArchive
    from structlog.stdlib import BoundLogger

# shown in the entry as their own quantities, not among `options`
_OWN_OPTIONS = {'beamline_name'}


def _upload_root(archive: EntryArchive, mainfile: str) -> Path:
    """The upload's raw folder; without an upload (`nomad parse`), the recipe's folder."""
    context = archive.m_context
    if context is not None and getattr(context, 'upload_files', None) is not None:
        return Path(context.raw_path()).resolve()
    return Path(mainfile).resolve().parent


def _within(path: Path, root: Path) -> bool:
    return path.resolve().is_relative_to(root)


def _tail(text: str, lines: int) -> str:
    return '\n'.join(text.rstrip().splitlines()[-lines:]) if lines > 0 else ''


class _Failed(Exception):
    def __init__(self, message: str, log: str = ''):
        super().__init__(message)
        self.log = log


class NeXusCreatorRecipeParser(MatchingParser):
    def __init__(self, run_conversion: bool = True, max_log_lines: int = 200, **kwargs):
        super().__init__(**kwargs)
        self.run_conversion = run_conversion
        self.max_log_lines = max_log_lines

    def parse(
        self,
        mainfile: str,
        archive: EntryArchive,
        logger: BoundLogger,
        child_archives: dict[str, EntryArchive] | None = None,
    ) -> None:
        from nomad_nexuscreator.schema_packages.schema_package import (
            NeXusCreatorRecipe,
            RecipeAnswer,
        )

        recipe_path = Path(mainfile).resolve()
        data = NeXusCreatorRecipe(file_name=recipe_path.name)
        archive.data = data
        if archive.metadata is not None:
            archive.metadata.entry_name = recipe_path.name

        # what the recipe says, for the entry (a broken recipe still gets one, with the error)
        try:
            content = yaml.safe_load(recipe_path.read_text(encoding='utf-8'))
        except (OSError, yaml.YAMLError):
            content = None
        if not isinstance(content, dict):
            content = {}
        self._describe(data, content, RecipeAnswer)

        try:
            self._run(recipe_path, content, archive, data, logger)
        except _Failed as failure:
            data.status = 'failed'
            data.message = str(failure)
            if failure.log:
                data.log = _tail(failure.log, self.max_log_lines)
            logger.error('NeXusCreator recipe failed', details=str(failure))

    def _run(self, recipe_path: Path, content: dict, archive, data, logger) -> None:
        from nexuscreator.recipe import RecipeError, load

        root = _upload_root(archive, str(recipe_path))
        try:
            flags = load(recipe_path, confine_to=root)
        except RecipeError as exc:
            raise _Failed(str(exc)) from None
        if str(flags.get('proposal_number') or '').strip():
            raise _Failed(
                'proposal_number writes ICAT dataset folders: not available in NOMAD'
            )

        recorded = (content.get('result') or {}).get('outputs') or []
        expected = [Path(flags['output_path'])] if flags.get('output_path') else []
        expected += [recipe_path.parent / str(o) for o in recorded]
        present = [p for p in expected if _within(p, root) and p.is_file()]
        if present:
            data.status = 'already_converted'
            data.message = 'The output is in the upload; delete it to convert again.'
            data.outputs = sorted(
                {p.resolve().relative_to(root).as_posix() for p in present}
            )
            return
        if not self.run_conversion:
            data.status = 'not_run'
            data.message = 'Conversion is switched off in this NOMAD (run_conversion).'
            return
        upload = getattr(archive.m_context, 'upload', None)
        if upload is not None and getattr(upload, 'published', False):
            raise _Failed(
                'The upload is published: its output can no longer be written.'
            )

        written, log = self._convert(flags, data, root)
        outside = [p for p in written if not _within(p, root)]
        if (
            outside
        ):  # load() confines the paths; a beamline that writes elsewhere is a bug
            raise _Failed(f'NeXusCreator wrote outside the upload: {outside}', log)
        data.outputs = [p.resolve().relative_to(root).as_posix() for p in written]
        if not written:
            raise _Failed('NeXusCreator wrote no output (see the log).', log)
        data.status = 'converted'
        if 'Error:' in log:
            data.message = 'Converted, with errors in the log.'

        if upload is None:
            return  # `nomad parse`: the files are written, there is no upload to process them
        for output in data.outputs:
            try:
                archive.m_context.process_updated_raw_file(output, allow_modify=True)
            except (
                Exception
            ) as exc:  # the conversion stays; the entry says what went wrong
                logger.warning('processing a converted file failed', exc_info=exc)
                data.message = (
                    f'{output} written, but NOMAD could not process it: {exc}'
                )

    def _convert(self, flags: dict, data, root: Path) -> tuple[list[Path], str]:
        """Run the conversion, NeXusCreator's output captured: (files written, output)."""
        from nexuscreator import __version__
        from nexuscreator.creator import NeXusCreator

        flags['write_recipe'] = False  # no files nobody asked for
        creator = NeXusCreator()
        buffer = io.StringIO()
        try:
            with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
                returned = creator.execute_conversion(flags)
        except Exception as exc:
            log = buffer.getvalue().replace(f'{root}{os.sep}', '')
            raise _Failed(f'NeXusCreator failed: {exc}', log) from exc
        # paths relative to the upload: the server's folders are nobody's business
        log = buffer.getvalue().replace(f'{root}{os.sep}', '')
        data.nexuscreator_version = __version__
        data.log = _tail(log, self.max_log_lines)
        if returned is False:
            raise _Failed('NeXusCreator stopped (see the log).', log)
        return [Path(p) for p in creator.written_outputs], log

    @staticmethod
    def _describe(data, content: dict, answer_section) -> None:
        def text(value):
            return None if value is None else str(value)

        source = content.get('input') or {}
        definition = content.get('definition') or {}
        options = content.get('options') or {}
        result = content.get('result') or {}
        data.description = text(content.get('description'))
        if isinstance(source, dict):
            data.input_path = text(source.get('path'))
        if isinstance(definition, dict):
            data.definition_file = text(definition.get('file'))
            data.auto_definition = bool(definition.get('auto')) or None
        if isinstance(content.get('output'), dict):
            data.output_path = text(content['output'].get('path'))
        if isinstance(options, dict):
            data.beamline = text(options.get('beamline_name'))
            data.options = [
                f'{k}: {v}' for k, v in options.items() if k not in _OWN_OPTIONS
            ]
        if isinstance(result, dict):
            data.recorded_nexuscreator_version = text(
                result.get('nexuscreator_version')
            )
        answers = content.get('answers')
        if isinstance(answers, dict):
            for question, answer in answers.items():
                data.answers.append(
                    answer_section(
                        question=str(question),
                        answer='' if answer is None else str(answer),
                    )
                )
