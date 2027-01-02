# //// Neoffice — added file (no upstream equivalent): someone who manages a course takes it as one of its learners.
import frappe

from lms.lms.neoffice_own_course import take_course
from lms.lms.student_view import enroll_self
from lms.lms.test_helpers import BaseTestUtils
from lms.lms.utils import get_membership


class TestTakeOwnCourse(BaseTestUtils):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		suffix = frappe.generate_hash(length=6)
		cls.author = cls._create_user(
			f"own-a-{suffix}@example.com", "Author", suffix, ["Course Creator"]
		).name
		cls.learner = cls._create_user(f"own-l-{suffix}@example.com", "Learner", suffix, ["LMS Student"]).name
		cls._require_no_moderators(cls.author, cls.learner)
		cls.course = cls._create_course(f"Own course {suffix}", cls.author).name

	def enrolled(self):
		return frappe.db.get_value("LMS Course", self.course, "enrollments") or 0

	def test_they_become_a_learner_like_any_other(self):
		before = self.enrolled()
		frappe.set_user(self.author)
		take_course(self.course)
		take_course(self.course)  # pressed twice: nothing more
		self.assertEqual(get_membership(self.course).member_type, "Student")
		self.assertEqual(self.enrolled(), before + 1)

	def test_the_trial_of_student_view_becomes_the_real_one_with_what_was_done(self):
		before = self.enrolled()
		frappe.set_user(self.author)
		enroll_self("LMS Course", self.course)
		trial = get_membership(self.course)
		self.assertEqual(trial.member_type, "Staff")
		frappe.db.set_value("LMS Enrollment", trial.name, "progress", 40)
		take_course(self.course)
		real = get_membership(self.course)
		self.assertEqual((real.name, real.member_type, real.progress), (trial.name, "Student", 40))
		self.assertEqual(self.enrolled(), before + 1)

	def test_what_keeps_a_learner_out_keeps_the_team_out_of_this_door(self):
		for field, value in (("published", 0), ("paid_course", 1), ("disable_self_learning", 1)):
			with self.subTest(field=field):
				frappe.db.set_value(
					"LMS Course", self.course, {"published": 1, "paid_course": 0, field: value}
				)
				frappe.set_user(self.author)
				with self.assertRaises(frappe.ValidationError):
					take_course(self.course)
				self.assertFalse(get_membership(self.course))
				frappe.set_user("Administrator")

	def test_it_is_not_the_door_of_a_learner(self):
		frappe.set_user(self.learner)
		with self.assertRaises(frappe.PermissionError):
			take_course(self.course)
