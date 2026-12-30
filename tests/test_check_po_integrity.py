"""Regression tests for the read-only translation integrity gate."""

import copy
from pathlib import Path
import subprocess
import tempfile
import unittest

import polib

from scripts.check_po_integrity import check_catalog


class IntegrityTests(unittest.TestCase):
    def catalog(self, source="Hello", translated="Hola"):
        catalog = polib.POFile()
        catalog.metadata = {
            "PO-Revision-Date": "2026-12-24 00:43-0600",
            "Last-Translator": "Contributor <person@example.com>",
            "Plural-Forms": "nplurals=2; plural=(n != 1);",
        }
        catalog.append(polib.POEntry(msgid=source, msgstr=translated))
        return catalog

    def test_valid_translation(self):
        self.assertEqual(check_catalog(self.catalog()), [])

    def test_missing_and_fuzzy(self):
        catalog = self.catalog(translated="")
        self.assertTrue(check_catalog(catalog))
        catalog[0].msgstr = "Hola"
        catalog[0].flags = ["fuzzy"]
        self.assertTrue(check_catalog(catalog))

    def test_full_role_label_target_domain_modifier_and_multiplicity(self):
        source = ":py:class:`~Thing` and :ref:`Title <anchor>` twice :ref:`Title <anchor>`"
        good = self.catalog(source, source.replace(" and ", " y ").replace(" twice ", " dos veces "))
        self.assertEqual(check_catalog(good), [])
        for old, new in [("Title", "Título"), ("anchor", "other"), ("~Thing", "Thing"), (":py:class:", ":class:")]:
            bad = copy.deepcopy(good)
            bad[0].msgstr = bad[0].msgstr.replace(old, new)
            self.assertTrue(check_catalog(bad))
        good[0].msgstr = good[0].msgstr.replace(" :ref:`Title <anchor>`", "", 1)
        self.assertTrue(check_catalog(good))

    def test_urls_preserved_but_external_display_labels_translatable(self):
        catalog = self.catalog("`Title <https://example.com/page>`_", "`Título <https://example.com/page>`_")
        self.assertEqual(check_catalog(catalog), [])
        catalog[0].msgstr = catalog[0].msgstr.replace("/page", "/other")
        self.assertTrue(check_catalog(catalog))

    def test_source_identity_and_metadata(self):
        original = self.catalog()
        translated = copy.deepcopy(original)
        translated[0].msgstr = "Buenos días"
        self.assertEqual(check_catalog(translated, original), [])
        translated[0].msgctxt = "new context"
        self.assertTrue(check_catalog(translated, original))
        translated = copy.deepcopy(original)
        translated.metadata["Language"] = "unexpected addition"
        self.assertTrue(check_catalog(translated, original))

    def test_metadata_values_and_timestamp(self):
        catalog = self.catalog()
        self.assertEqual(check_catalog(catalog, identity=catalog.metadata["Last-Translator"], revision_date=catalog.metadata["PO-Revision-Date"]), [])
        self.assertTrue(check_catalog(catalog, identity="Other <other@example.com>"))
        catalog.metadata["PO-Revision-Date"] = "2026-12-24 00:43"
        self.assertTrue(check_catalog(catalog))

    def test_plural_completeness_and_sources(self):
        catalog = self.catalog()
        catalog[0].msgid = ":ref:`One <one>`"
        catalog[0].msgid_plural = ":ref:`Many <many>`"
        catalog[0].msgstr = ""
        catalog[0].msgstr_plural = {0: ":ref:`One <one>`", 1: ":ref:`Many <many>`"}
        self.assertEqual(check_catalog(catalog), [])
        del catalog[0].msgstr_plural[1]
        self.assertTrue(check_catalog(catalog))

    def test_obsolete_entries_are_not_completeness_or_role_failures(self):
        catalog = self.catalog(":ref:`Old`", "")
        catalog[0].obsolete = True
        self.assertEqual(check_catalog(catalog), [])

    def test_generated_availability_is_not_silently_waived(self):
        catalog = self.catalog("Availability", ":ref:`Disponibilidad <availability>`")
        self.assertTrue(check_catalog(catalog))
        catalog[0].occurrences = [("../Doc/library/subprocess.rst", "598")]
        self.assertEqual(check_catalog(catalog), [])
        for text in ("Disponibilidad", ":ref:`Wrong <availability>`", ":ref:`Disponibilidad <other>`",
                     ":ref:`Disponibilidad <availability>` :mod:`os`"):
            catalog[0].msgstr = text
            self.assertTrue(check_catalog(catalog))
        catalog[0].msgstr = ":ref:`Disponibilidad <availability>`"
        catalog[0].msgctxt = "unrelated"
        self.assertTrue(check_catalog(catalog))

    def test_cli_is_read_only_and_has_failure_exit_status(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "check_po_integrity.py"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.po"
            self.catalog(translated="").save(str(path))
            before = path.read_bytes()
            result = subprocess.run([__import__("sys").executable, str(script), str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(path.read_bytes(), before)
            self.assertIn("missing/fuzzy", result.stdout)


if __name__ == "__main__":
    unittest.main()
