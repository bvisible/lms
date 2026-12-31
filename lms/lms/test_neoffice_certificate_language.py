# //// Neoffice — added file (no upstream equivalent)
# The certificate a learner receives is written in the learner's language, whole: upstream glued it from pieces that had no
# translation, so a French course ended on an English page.

import json
import re

import frappe
from frappe.gettext.translate import get_catalog
from frappe.utils import nowdate

from lms.lms.test_helpers import BaseTestUtils

TEMPLATE = ("lms", "print_format", "certificate", "certificate.json")


class TestNeofficeCertificateLanguage(BaseTestUtils):
	def setUp(self):
		super().setUp()
		with open(frappe.get_app_path("lms", *TEMPLATE), encoding="utf-8") as f:
			self.html = json.load(f)["html"]

	def test_every_text_of_the_certificate_is_translated(self):
		texts = set(re.findall(r'_\("([^"]+)"\)', self.html))
		self.assertGreaterEqual(len(texts), 4)
		for lang in ("fr", "de", "it"):
			catalog = get_catalog("lms", lang)
			for text in sorted(texts):
				with self.subTest(lang=lang, text=text):
					message = catalog.get(text)
					self.assertTrue(message and message.string, "no translation")

	def test_the_title_and_the_date_are_inside_one_sentence(self):
		mark = frappe.generate_hash(length=6).lower()
		member = self._create_user(f"cert-lang-{mark}@example.com", "Claire", "Berger", ["LMS Student"]).name
		teacher = self._create_user(
			f"cert-teach-{mark}@example.com", "Luc", "Meylan", ["Course Creator"]
		).name
		course = self._create_course(title=f"Vis & boulons {mark}", instructor=teacher)
		certificate = frappe._dict(member=member, course=course.name, issue_date=nowdate(), evaluator=None)
		page = " ".join(frappe.render_template(self.html, {"doc": certificate}).split())
		title = f'<span style="font-weight: 900;">Vis &amp; boulons {mark}</span>'
		self.assertIn(
			f"has successfully completed the course {title}, including all required assessments, on ", page
		)
