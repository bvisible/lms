# //// Neoffice — added file (no upstream equivalent)
# The browser keeps the texts of Learning until one of them changes. It loaded them again at every page: 12 MB on an ERP.

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.core.doctype.translation.translation import clear_user_translation_cache
from frappe.translate import get_user_lang
from werkzeug.datastructures import Headers

from lms.lms.api import get_translations
from lms.lms.test_helpers import BaseTestUtils
from lms.www import _lms

OWN = "/api/method/lms.lms.api.get_translations"


def neoffice_translations():
	"""Read by each test: on a code without the module, the tests that do not need it still say what is wrong."""
	return frappe.get_module("lms.lms.neoffice_translations")


class TestNeofficeTranslations(BaseTestUtils):
	def test_an_endpoint_another_app_lends_to_frappe_is_not_taken_for_the_cached_one(self):
		lent = SimpleNamespace(get_boot_translations=lambda: {})
		with patch.object(frappe, "translate", lent):
			self.assertEqual(_lms.translations_url(), OWN)
		newer = SimpleNamespace(get_boot_translations=lambda: {}, get_translation_version=lambda: "v9")
		with patch.object(frappe, "translate", newer):
			self.assertEqual(_lms.translations_url(), "/api/method/frappe.translate.get_boot_translations")
			self.assertEqual(_lms.translations_version(), "v9")

	def test_a_translation_of_the_site_gives_another_version(self):
		lang = get_user_lang()
		texts_version = neoffice_translations().texts_version
		text = f"A word of the house {frappe.generate_hash(length=8)}"
		before = texts_version(lang)
		self.assertEqual(before, texts_version(lang))
		# After tearDown has undone the row, the dictionary made with it goes too.
		self.addCleanup(clear_user_translation_cache, lang)
		frappe.get_doc(
			{"doctype": "Translation", "language": lang, "source_text": text, "translated_text": "Un mot"}
		).insert()
		self.assertEqual(get_translations().get(text), "Un mot")
		if neoffice_translations().process_token_field:
			self.assertNotEqual(before, texts_version(lang))

	def test_the_browser_keeps_them(self):
		held = {name: getattr(frappe.local, name, None) for name in ("request", "response_headers")}
		frappe.local.request = frappe._dict(method="GET", path=OWN)
		frappe.local.response_headers = Headers()
		try:
			get_translations()
			self.assertEqual(frappe.local.response_headers.get("Cache-Control"), "private,max-age=604800")
		finally:
			for name, value in held.items():
				setattr(frappe.local, name, value)
