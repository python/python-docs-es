"""Read-only PO integrity gate; not translation-quality or Sphinx validation."""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path
import re
import subprocess

import polib

if __package__:
    from .check_sphinx_references import reference_source
else:
    from check_sphinx_references import reference_source


ROLE = re.compile(r"(?<![\\\w]):([\w-]+(?::[\w-]+)*):`((?:\\.|[^`])+)`")
URL = re.compile(r"https?://[^\s<>`]+")


def source_identities(catalog):
    """Compare parsed source content, not gettext wrapping or header order."""
    return [
        (entry.msgid, entry.msgid_plural, entry.msgctxt,
         entry.occurrences, entry.obsolete)
        for entry in catalog
    ]


def role_strings(text):
    """Keep complete role strings, including labels, domains and modifiers."""
    return Counter(match.group(0) for match in ROLE.finditer(text))


def check_catalog(catalog, baseline=None, identity=None, revision_date=None):
    """Return defects without changing the catalog or accepting exceptions."""
    defects = []
    if baseline is not None:
        if source_identities(baseline) != source_identities(catalog):
            defects.append("source identities differ from the selected Git baseline")
        editable = {"Last-Translator", "PO-Revision-Date"}
        original_metadata = {k: v for k, v in baseline.metadata.items() if k not in editable}
        actual_metadata = {k: v for k, v in catalog.metadata.items() if k not in editable}
        if original_metadata != actual_metadata:
            defects.append("unrelated header metadata differs from baseline")
    if identity is not None and catalog.metadata.get("Last-Translator") != identity:
        defects.append("Last-Translator does not match the supplied identity")
    stamp = catalog.metadata.get("PO-Revision-Date", "")
    try:
        parsed = datetime.strptime(stamp, "%Y-%m-%d %H:%M%z")
        if parsed.strftime("%Y-%m-%d %H:%M%z") != stamp:
            defects.append("PO-Revision-Date is not in canonical timezone-aware format")
    except ValueError:
        defects.append("PO-Revision-Date is not a valid timezone-aware timestamp")
    if revision_date is not None and stamp != revision_date:
        defects.append("PO-Revision-Date does not match the supplied final-edit timestamp")
    for entry in catalog:
        if entry.obsolete:
            continue
        location = f"line {entry.linenum}"
        if entry.fuzzy or not entry.translated():
            defects.append(f"{location}: missing/fuzzy translation")
        if entry.msgid_plural:
            count = re.search(r"\bnplurals\s*=\s*([1-9][0-9]*)\s*;", catalog.metadata.get("Plural-Forms", ""))
            required = set(str(index) for index in range(int(count.group(1)))) if count else set()
            if not required or {str(index) for index in entry.msgstr_plural} != required:
                defects.append(f"{location}: plural translations do not match nplurals")
        translations = (
            [(entry.msgid if str(index) == "0" else entry.msgid_plural, text)
             for index, text in entry.msgstr_plural.items()]
            if entry.msgid_plural else [(entry.msgid, entry.msgstr)]
        )
        for index, (source, translated) in enumerate(translations):
            label = f"{location}, translation {index}"
            expected = reference_source(entry, source)
            if expected != source and translated != expected:
                defects.append(f"{label}: generated Availability label differs from expected role")
            if role_strings(expected) != role_strings(translated):
                defects.append(f"{label}: complete role strings differ (including labels)")
            if Counter(URL.findall(source)) != Counter(URL.findall(translated)):
                defects.append(f"{label}: external URL multisets differ")
    return defects


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--base", help="Git revision used to verify original source identities")
    parser.add_argument("--identity", help="Verified contributor: Name <email>")
    parser.add_argument("--revision-date", help="Exact timestamp captured at the final edit")
    args = parser.parse_args(argv)
    failures = 0
    try:
        root = None
        if args.base is not None:
            root = Path(subprocess.check_output(
                ["git", "rev-parse", "--show-toplevel"], text=True
            ).strip()).resolve()
        for path in args.files:
            if path.suffix != ".po" or not path.is_file():
                parser.error(f"not an existing PO file: {path}")
            catalog = polib.pofile(str(path))
            baseline = None
            if root is not None:
                relative = path.resolve().relative_to(root).as_posix()
                original = subprocess.check_output(
                    ["git", "show", "--end-of-options", f"{args.base}:{relative}"],
                    cwd=root, text=True,
                )
                baseline = polib.pofile(original)
            defects = check_catalog(catalog, baseline, args.identity, args.revision_date)
            for defect in defects:
                print(f"{path}: {defect}")
            failures += len(defects)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"Cannot validate PO integrity: {error}\n")
    print(f"Checked {len(args.files)} PO file(s); integrity defects: {failures}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
