# //// Neoffice — added file (no upstream equivalent).
"""An application's own account, marked "service" by neoffice_theme, is nobody to manage or to enrol (maintenance#4015)."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from lms.lms import api, bulk_enrollment

HIDDEN = "neo-lms-application@yopmail.com"
PERSON = "neo-lms-person@yopmail.com"


class TestAnApplicationAccountIsNobodyToEnrol(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for email in (HIDDEN, PERSON):
			if not frappe.db.exists("User", email):
				frappe.get_doc(
					{"doctype": "User", "email": email, "first_name": "Neolms", "send_welcome_email": 0}
				).insert(ignore_permissions=True)
		if frappe.db.has_column("User", "neo_external_account"):
			frappe.db.set_value("User", HIDDEN, "neo_external_account", "service")
		else:
			# A site without neoffice_theme has no mark to set: stand in for it, the two lists are what is tested.
			for module in (api, bulk_enrollment):
				patcher = patch.object(module, "hidden_accounts", return_value=[HIDDEN])
				patcher.start()
				self.addCleanup(patcher.stop)

	def test_the_members_list_leaves_it_out(self):
		names = [row.name for row in api.get_members(search="neo-lms-")]
		self.assertEqual(names, [PERSON])

	def test_the_enrolment_picker_leaves_it_out(self):
		found = bulk_enrollment.search_users("LMS Course", "no-such-course", "neo-lms-", False, 10, None)
		self.assertEqual([row["value"] for row in found], [PERSON])
