"""Check PO cross-reference role/target multiplicity without building Sphinx.

This is a static preflight, not a Sphinx parser. Explicit display labels may
be translated, but reference roles, targets, and occurrence counts must remain.
Generated references and source/PO drift still require actual Sphinx validation.
"""

import argparse
from collections import Counter
from pathlib import Path
import re

import polib


ROLE = re.compile(r"(?<![\\\w]):([\w-]+(?::[\w-]+)*):`((?:\\.|[^`])+)`")
REFERENCE_ROLES = frozenset(
    "mod func data const class meth attr exc obj ref doc term token keyword "
    "option program envvar pep rfc numref any opcode monitoring-event "
    "type macro member var struct union enum enumerator expr concept "
    "namespace identifier".split()
)


GENERATED_AVAILABILITY_SOURCES = frozenset({
    "../Doc/library/asyncio-eventloop.rst",
    "../Doc/library/asyncio-policy.rst",
    "../Doc/library/shutil.rst",
    "../Doc/library/subprocess.rst",
    "../Doc/library/syslog.rst",
    "../Doc/includes/wasm-notavail.rst",
    "../Doc/includes/wasm-mobile-notavail.rst",
})


def reference_source(entry, source):
    """Model only the known directive-generated Availability label.

    Unknown origins, contexts and plurals retain ordinary strict comparison.
    Actual Sphinx validation is still required for generated references.
    """
    origins = {path for path, _ in entry.occurrences}
    if (source == entry.msgid == "Availability" and not entry.msgctxt
            and not entry.msgid_plural and origins
            and origins <= GENERATED_AVAILABILITY_SOURCES):
        return ":ref:`Disponibilidad <availability>`"
    return source


def references(text):
    """Return a multiset of (role, target), ignoring explicit display labels."""
    result = Counter()
    for match in ROLE.finditer(text):
        role, body = match.groups()
        if role.split(":")[-1] not in REFERENCE_ROLES:
            continue
        explicit = re.fullmatch(r".*?\s*<([^<>]+)>\s*", body, re.DOTALL)
        target = explicit.group(1) if explicit else body
        target = " ".join(target.split())
        # Preserve modifiers as well as the target. Reordering is harmless.
        result[(role, target)] += 1
    return result


def check_file(path):
    failures = 0
    for entry in polib.pofile(str(path)):
        if entry.obsolete:
            continue
        translations = (
            [(entry.msgid if str(index) == "0" else entry.msgid_plural, text,
              f"msgstr[{index}]")
             for index, text in entry.msgstr_plural.items()]
            if entry.msgid_plural else [(entry.msgid, entry.msgstr, "msgstr")]
        )
        for source, translated, label in translations:
            # Missing/fuzzy completeness is enforced separately.
            if not translated:
                continue
            expected = reference_source(entry, source)
            original, actual = references(expected), references(translated)
            if original == actual and (expected == source or translated == expected):
                continue
            failures += 1
            print(f"{path}:{entry.linenum}: {label}: inconsistent Sphinx references")
            if entry.occurrences:
                print("  source: " + ", ".join(f"{p}:{n}" for p, n in entry.occurrences))
            if expected != source and translated != expected:
                print(f"  expected generated label: {expected}")
            for heading, difference in (("missing", original - actual),
                                        ("extra/changed", actual - original)):
                for (role, target), count in sorted(difference.items()):
                    print(f"  {heading}: :{role}:`{target}` (x{count})")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path,
                        help="PO files or directories (recursively checked)")
    args = parser.parse_args()
    files = set()
    for path in args.paths:
        if path.is_dir():
            found = set(path.rglob("*.po"))
            if not found:
                parser.error(f"no PO files in {path}")
            files.update(found)
        elif path.is_file() and path.suffix == ".po":
            files.add(path)
        else:
            parser.error(f"not a PO file or directory: {path}")
    try:
        failures = sum(check_file(path) for path in sorted(files))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Cannot check PO files: {error}\n")
    print(f"Checked {len(files)} PO file(s); reference mismatches: {failures}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
