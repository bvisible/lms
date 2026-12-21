# //// Neoffice — added file (no upstream equivalent): the batch confirmation mail never ends the caller's transaction
# //// (a bulk enrolment enrols each member inside its own savepoint). On 16 upstream sends it from the insert, and our
# //// frappe fork defers its immediate send to the caller's commit (neoffice-maintenance#2654).
from unittest.mock import patch

import frappe

from lms.lms.doctype.lms_batch_enrollment import lms_batch_enrollment
from lms.lms.test_helpers import BaseTestUtils


class TestBatchConfirmationMailAfterCommit(BaseTestUtils):
	def setUp(self):
		super().setUp()
		suffix = frappe.generate_hash(length=8)
		self._create_user(
			"frappe@example.com", "Frappe", "Admin", ["Moderator", "Course Creator", "Batch Evaluator"]
		)
		self._create_evaluator()
		course = self._create_course(title=f"Batch mail course {suffix}")
		self.batch = self._create_batch(course.name, title=f"Batch mail {suffix}")
		self.student = self._create_user(
			f"batch-mail-student-{suffix}@example.com", "Mail", "Student", ["LMS Student"]
		)

	def test_the_mail_sent_from_the_insert_waits_for_the_commit(self):
		"""A send forced out at once commits, and destroys the per-member savepoint of a bulk enrolment."""
		real_send_mail = lms_batch_enrollment.send_mail

		def send_mail_as_a_request_does(doc):
			# under test frappe only queues the mail: in_test off takes the path a request takes
			with patch.object(frappe, "in_test", False):
				real_send_mail(doc)

		with (
			patch.dict(frappe.conf, {"mail_login": "dummy@example.com"}),
			patch.object(lms_batch_enrollment, "send_mail", side_effect=send_mail_as_a_request_does),
			patch.object(frappe.db, "commit") as commit,
		):
			enrollment = self._create_batch_enrollment(self.student.name, self.batch.name)

		commit.assert_not_called()
		self.assertTrue(
			frappe.db.get_value("LMS Batch Enrollment", enrollment.name, "confirmation_email_sent")
		)

	def test_a_job_left_in_the_queue_by_version_15_still_sends(self):
		with patch.object(lms_batch_enrollment, "send_mail"):
			enrollment = self._create_batch_enrollment(self.student.name, self.batch.name)

		with patch.object(lms_batch_enrollment, "send_confirmation_email") as send:
			lms_batch_enrollment.send_confirmation_email_job(enrollment.name)
			lms_batch_enrollment.send_confirmation_email_job("an enrolment that was rolled back")

		send.assert_called_once()
		self.assertEqual(send.call_args.args[0].name, enrollment.name)
