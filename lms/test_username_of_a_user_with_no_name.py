# //// Neoffice — added file (no upstream equivalent).
"""Choosing a username ends on any User document, a partial one with no name included (maintenance#3494)."""

import signal

import frappe
from frappe.tests.utils import FrappeTestCase

from lms.lms.user import validate_username_duplicates


class TestTheUsernameOfAUserWithNoName(FrappeTestCase):
	def _choose(self, **values):
		user = frappe.get_doc({"doctype": "User", **values})

		def never_ended(*args):
			raise AssertionError("choosing the username never ended")

		previous = signal.signal(signal.SIGALRM, never_ended)
		signal.alarm(10)
		try:
			validate_username_duplicates(user, "validate")
		finally:
			signal.alarm(0)
			signal.signal(signal.SIGALRM, previous)
		return user.username

	def test_no_name_takes_the_address(self):
		self.assertEqual(self._choose(email="nameless.pupil@yopmail.com"), "namelesspupil")

	def test_a_document_with_no_address_either_still_ends(self):
		self.assertTrue(self._choose(name="nameless.other@yopmail.com"))

	def test_a_name_still_makes_the_username(self):
		self.assertEqual(self._choose(email="x1@yopmail.com", full_name="Zelda Quorin"), "zelda-quorin")
