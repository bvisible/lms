# //// Neoffice — added file (no upstream equivalent): who is invited to an evaluation.
"""An evaluation's calendar event invites the learner and the evaluator, whether or not they have a contact.

A participant of an event names a record. Upstream names the contact Frappe makes with every account; our
Frappe makes none, so the participant could not be saved, and the evaluation got no event, no meeting link
and no invitation.
"""

import frappe

from lms.lms.doctype.lms_certificate_request.lms_certificate_request import add_participants, create_event
from lms.lms.test_helpers import BaseTestUtils

LEARNER = "neo.eval.learner@example.com"
EVALUATOR = "neo.eval.evaluator@example.com"


class TestTheParticipantsOfAnEvaluation(BaseTestUtils):
	def setUp(self):
		super().setUp()
		self._create_user(LEARNER, "Lea", "Learner", ["LMS Student"])
		self._create_user(EVALUATOR, "Eva", "Luator", ["Batch Evaluator"])
		frappe.db.delete("Contact", {"email_id": ["in", [LEARNER, EVALUATOR]]})

	def participants(self):
		evaluation = frappe._dict(
			member=LEARNER,
			member_name="Lea Learner",
			evaluator=EVALUATOR,
			date=frappe.utils.nowdate(),
			start_time="10:00:00",
			end_time="10:30:00",
		)
		event = create_event(evaluation)
		add_participants(evaluation, event)
		event.reload()
		event.save()  # what update_meeting_details does next: the participants must stand a save of the event
		return {row.email: (row.reference_doctype, row.reference_docname) for row in event.event_participants}

	def test_people_without_a_contact_are_named_by_their_account(self):
		self.assertEqual(
			self.participants(), {LEARNER: ("User", LEARNER), EVALUATOR: ("User", EVALUATOR)}
		)

	def test_a_contact_is_named_where_there_is_one(self):
		contact = frappe.get_doc(
			{"doctype": "Contact", "first_name": "Lea", "email_ids": [{"email_id": LEARNER, "is_primary": 1}]}
		).insert()
		self.assertEqual(
			self.participants(), {LEARNER: ("Contact", contact.name), EVALUATOR: ("User", EVALUATOR)}
		)
