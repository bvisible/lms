# //// Neoffice — added file (no upstream equivalent)
# The mail that announces a certificate brings it: attached, and by a link that asks a reader who is not signed in to sign in,
# where upstream's link answered a refusal.

from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlsplit

import frappe
from bs4 import BeautifulSoup
from frappe.utils import nowdate

from lms.lms.doctype.lms_certificate.lms_certificate import get_default_certificate_template
from lms.lms.test_helpers import BaseTestUtils


class TestNeofficeCertificateMail(BaseTestUtils):
	def setUp(self):
		super().setUp()
		mark = frappe.generate_hash(length=6).lower()
		self.member = self._create_user(
			f"cert-mail-{mark}@example.com", "Claire", "Berger", ["LMS Student"]
		).name
		teacher = self._create_user(
			f"cert-teach-{mark}@example.com", "Luc", "Meylan", ["Course Creator"]
		).name
		self.course = self._create_course(title=f"Vis et boulons {mark}", instructor=teacher).name
		self.certificate = frappe.get_doc(
			{
				"doctype": "LMS Certificate",
				"name": f"cert{mark}",
				"member": self.member,
				"member_name": "Claire Berger",
				"course": self.course,
				"issue_date": nowdate(),
				"template": get_default_certificate_template(),
			}
		)

	def _mail(self):
		with patch("frappe.sendmail") as sendmail:
			self.certificate.send_mail()
		return sendmail.call_args.kwargs

	def test_the_certificate_is_attached(self):
		(attached,) = self._mail()["attachments"]
		self.assertEqual(attached["print_format_attachment"], 1)
		self.assertEqual((attached["doctype"], attached["name"]), ("LMS Certificate", self.certificate.name))
		self.assertEqual(attached["print_format"], self.certificate.template)
		self.assertTrue(attached["file_name"].endswith(self.course))

	def _page(self):
		return frappe.render_template("templates/emails/certification.html", self._mail()["args"])

	def test_the_greeting_is_one_sentence_of_learning(self):
		with patch.object(frappe.local, "lang", "fr"):
			self.assertEqual(
				BeautifulSoup(self._page(), "html.parser").find("p").get_text(strip=True),
				"Bonjour Claire Berger,",
			)

	def test_the_link_goes_by_the_sign_in_page(self):
		page = self._page()
		(link,) = BeautifulSoup(page, "html.parser").find_all("a")
		address = urlsplit(link["href"])
		self.assertEqual(address.path, "/login")
		aim = urlsplit(parse_qs(address.query)["redirect-to"][0])
		self.assertEqual(aim.path, "/api/method/frappe.utils.print_format.download_pdf")
		asked = parse_qs(aim.query)
		self.assertEqual(asked["name"], [self.certificate.name])
		self.assertEqual(asked["format"], [unquote(self.certificate.template)])
