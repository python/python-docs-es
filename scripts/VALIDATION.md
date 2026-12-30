# Reproducible file-scoped PO validation

Run from the repository or isolated worktree root. With uv, use
`uv run --no-project --with-requirements requirements-own.txt` before each
Python/tool command below. Do not modify dependency files to run checks.

```sh
python scripts/list_missing_entries.py library/example.po
powrap --diff --check --quiet library/example.po
python scripts/check_spell.py library/example.po
sphinx-lint library/example.po
python scripts/check_sphinx_references.py library/example.po
python scripts/check_po_integrity.py library/example.po --base upstream/3.14 \
  --identity 'Contributor Name <email@example.com>' \
  --revision-date '2026-12-24 00:43-0600'
git diff --check
git diff --name-only
git diff --cached --name-only
```

Replace the example file, identity, timestamp and baseline. Use the verified
remote base or original pre-translation commit, **not the translated HEAD**,
when checking source identities. Capture the final-edit timestamp from
`date '+%Y-%m-%d %H:%M%z'`; read-only reviews must not refresh it.

`check_po_integrity.py` is read-only. Exit 0 means no detected defects, 1 means
integrity defects, and 2 means invalid arguments or unavailable input/Git data.
It checks active-entry completeness (including fuzzy and required plural
forms), parsed source identities against the optional Git baseline, unchanged
unrelated metadata, timezone-aware revision format, optional exact identity
and timestamp, complete Sphinx role-string multisets, and external URL
multisets. With no `--base`, source-identity comparison is not performed.
Timestamp validation cannot prove the time was actually captured at the edit.

## Complementary checks, not interchangeable checks

- `list_missing_entries.py` prints missing entries but does not fail solely
  because entries remain. The integrity gate supplies a nonzero completeness
  exit status. Neither can prove populated text is Spanish or accurate.
- `powrap --diff --check --quiet` is read-only; use `powrap FILE` to apply
  required wrapping, then inspect its diff and repeat the read-only check.
- `check_spell.py` checks spelling with repository/system dictionaries. It
  skips msgids containing newlines; inspect those translations manually.
- `sphinx-lint` checks supported reStructuredText syntax/style issues. It does
  not compare reference roles/targets between the English and Spanish strings.
- `check_sphinx_references.py` compares selected role/target multiplicity and
  modifiers, allowing translated explicit labels. It is a static preflight.
- `check_po_integrity.py` additionally enforces the translation-loop's stricter
  complete-role rule: explicit labels, domains, modifiers, and repeated
  occurrences must remain verbatim. External link labels may be translated,
  but URL targets must remain unchanged. Its regex checks are not an RST parser.

Neither static script proves Sphinx reference resolution or rendered output.
The source PO may contain plain `Availability`, while Sphinx injects a
reference. Both gates explicitly model this only for the known asyncio-eventloop,
asyncio-policy, shutil, subprocess, syslog and wasm include source locations,
without context or plural forms. The syslog, asyncio-policy and shutil origins
were verified against actual availability directives in pinned CPython source.
They require the exact translation `` :ref:`Disponibilidad <availability>` ``:
bare text, wrong labels/targets, duplicates and extra roles still fail. Unknown
or mixed source locations remain subject to ordinary strict comparison. This
is a regression-tested source model, not a waiver or proof of role resolution.
Validate generated references using the real pinned CPython/Sphinx configuration;
do not remove the role or claim an actual Sphinx build passed when it was not run.

A real parsing/translation-consistency check, when required, uses private
per-issue outputs and the build requirements:

```sh
uv run --no-project --with-requirements requirements.txt sphinx-build \
  -j 1 -W --keep-going -b dummy -d /private/issue-doctree \
  -D language=es . /private/issue-dummy
```

The dummy builder avoids HTML generation but a cold cache still reads the
project; it is not a file-only build. Generated/rendering concerns may also
require cached or full HTML validation. Never suppress consistency warnings.

## Regression tests

```sh
uv run --no-project --with-requirements requirements-own.txt python -m unittest discover -s tests -p 'test_check_po_integrity.py' -v
```

PR Validation sections should list only checks actually executed on that branch,
without outputs, counts or pass/fail annotations. Keep full results, operational
checkpoints and private build outputs outside tracked translation PR changes.
