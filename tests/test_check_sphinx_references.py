"""Focused regression tests for translation reference preflight."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

import polib

from scripts.check_sphinx_references import check_file, references


class ReferenceTests(unittest.TestCase):
    def test_monitoring_roles(self):
        source = ":mod:`sys` :monitoring-event:`CALL` :exc:`ValueError`"
        self.assertEqual(sum(references(source).values()), 3)
        self.assertFalse(references("sys CALL ValueError"))

    def test_explicit_labels_and_order(self):
        source = ":term:`closure variables <closure variable>` :ref:`scopes <annotation-scopes>`"
        translated = ":ref:`ámbitos <annotation-scopes>` :term:`variables de cierre <closure variable>`"
        self.assertEqual(references(source), references(translated))

    def test_duplicates_targets_and_domains(self):
        source = ":py:func:`~sys.gettrace` :monitoring-event:`CALL` :monitoring-event:`CALL`"
        self.assertNotEqual(references(source), references(":py:func:`~sys.gettrace` :monitoring-event:`CALL`"))
        self.assertNotEqual(references(":exc:`ValueError`"), references(":exc:`TypeError`"))
        self.assertNotEqual(references(":py:func:`~sys.gettrace`"), references(":func:`sys.gettrace`"))

    def test_empty_translations_obsolete_and_plural(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.po"
            po = polib.POFile()
            po.append(polib.POEntry(msgid=":mod:`sys`", msgstr=""))
            po.append(polib.POEntry(msgid=":mod:`os`", msgstr="os", obsolete=True))
            po.append(polib.POEntry(msgid="One :exc:`ValueError`", msgid_plural="Many :exc:`ValueError`",
                                   msgstr_plural={0: "Un :exc:`ValueError`", 1: "Muchos ValueError"}))
            po.save(str(path))
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(check_file(path), 1)
            self.assertIn("msgstr[1]", output.getvalue())
            self.assertIn("missing: :exc:`ValueError`", output.getvalue())

    def test_generated_availability_requires_exact_role_and_known_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.po"
            for origin in ("../Doc/library/asyncio-eventloop.rst", "../Doc/library/subprocess.rst",
                           "../Doc/library/asyncio-policy.rst", "../Doc/library/syslog.rst",
                           "../Doc/library/shutil.rst",
                           "../Doc/includes/wasm-notavail.rst", "../Doc/includes/wasm-mobile-notavail.rst"):
                for text, failures in ((":ref:`Disponibilidad <availability>`", 0),
                                       ("Disponibilidad", 1),
                                       (":ref:`Disponibilidad <wrong>`", 1),
                                       (":ref:`Other <availability>`", 1),
                                       (":ref:`Disponibilidad <availability>` :mod:`os`", 1)):
                    po = polib.POFile()
                    po.append(polib.POEntry(msgid="Availability", msgstr=text,
                                           occurrences=[(origin, "3")]))
                    po.save(str(path))
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(check_file(path), failures, (origin, text))
            for origins, context in (([], None), ([("../Doc/library/other.rst", "3")], None),
                                     ([("../Doc/library/subprocess.rst", "3"), ("unknown", "1")], None),
                                     ([("../Doc/library/subprocess.rst", "3")], "unrelated")):
                po = polib.POFile()
                po.append(polib.POEntry(msgid="Availability", msgstr=":ref:`Disponibilidad <availability>`",
                                       occurrences=origins, msgctxt=context))
                po.save(str(path))
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(check_file(path), 1)

    def test_pr_3950_regression(self):
        source = "Use :opcode:`LOAD_DEREF` for :term:`closure variables <closure variable>` in :ref:`annotation scopes <annotation-scopes>`."
        translated = "Usa :opcode:`LOAD_DEREF` en :ref:`annotation scopes <annotation-scopes>`."
        self.assertEqual(references(source) - references(translated),
                         {("term", "closure variable"): 1})


if __name__ == "__main__":
    unittest.main()
