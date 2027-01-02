# //// Neoffice — added file (no upstream equivalent): someone who manages a course takes it, as one of its learners.
# Upstream lets them try it in « Student view » only, where their enrolment is a « Staff » one: no certificate on the card, and no
# learner in any count. In a house where the whole team manages the courses, the team takes them too (Jérémy, 02.01.2027).
import frappe
from frappe import _

from lms.lms.doctype.lms_enrollment.lms_enrollment import _update_course_enrollments, update_enrollment
from lms.lms.permissions import can_author_course
from lms.lms.student_view import STAFF_MEMBER_TYPE


@frappe.whitelist(methods=["POST"])
def take_course(course: str) -> None:
	"""Enrols the caller in a course they manage. The trial enrolment « Student view » made becomes the real one, with what was done
	in it. What keeps a learner out of a course (a draft, a price, closed to self-learning) keeps the team out of this door too."""
	if not can_author_course(course):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	terms = frappe.db.get_value(
		"LMS Course", course, ["published", "paid_course", "disable_self_learning"], as_dict=True
	)
	if not terms.published:
		frappe.throw(_("You cannot enroll in an unpublished course."))
	if terms.disable_self_learning:
		frappe.throw(
			_(
				"You cannot enroll in this course as self-learning is disabled. Please contact the Administrator."
			)
		)
	if terms.paid_course:
		frappe.throw(_("You need to complete the payment for this course before enrolling."))

	member = frappe.session.user
	own = frappe.db.get_value(
		"LMS Enrollment", {"course": course, "member": member}, ["name", "member_type"], as_dict=True
	)
	if not own:
		frappe.get_doc({"doctype": "LMS Enrollment", "course": course, "member": member}).insert()
	elif own.member_type == STAFF_MEMBER_TYPE:
		update_enrollment(own.name, {"member_type": "Student"})
		_update_course_enrollments(course, increment=True)
