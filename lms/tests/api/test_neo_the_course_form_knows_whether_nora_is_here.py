# //// Neoffice — added file (no upstream equivalent): `has_nora` of the signed-in user, which the « New Course » form reads to
# //// offer Nora's band (neoffice-maintenance#4362).
from unittest.mock import patch

import frappe

from lms.lms.api import get_user_info
from lms.lms.test_helpers import BaseTestUtils


class TestTheCourseFormKnowsWhetherNoraIsHere(BaseTestUtils):
	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def test_the_field_follows_the_apps_of_the_site(self):
		author = self._create_user(
			f"author-{frappe.generate_hash(length=6)}@example.com", "Nadia", "Berthoud", ["Course Creator"]
		)
		frappe.set_user(author.name)
		apps = [app for app in frappe.get_installed_apps() if app != "nora"]
		for installed, expected in ((apps, False), ([*apps, "nora"], True)):
			with patch("frappe.get_installed_apps", return_value=installed):
				self.assertIs(get_user_info()["has_nora"], expected)
