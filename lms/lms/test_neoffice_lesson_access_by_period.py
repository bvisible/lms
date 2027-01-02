# //// Neoffice — added file (no upstream equivalent): our courses are sold by period, so a lesson closes when the period ends.
"""A lesson opens for the authors of its course and for a learner whose period runs; it closes before and after the period.

`neoffice_video.get_course_access` answers for the lesson and for the link of its film. It borrows from upstream who writes
a course: upstream 16.9 moved that rule, and every lesson of an enrolled learner failed on the import. Nothing of ours read it."""

import frappe
from frappe.utils import add_days, nowdate

from lms.lms.neoffice_video import get_course_access
from lms.lms.test_helpers import BaseTestUtils
from lms.lms.utils import get_lesson


class TestALessonOpensDuringThePeriodPaidFor(BaseTestUtils):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		run = frappe.generate_hash(length=6)
		cls.author = cls._create_user(f"period-author-{run}@example.com", "Anne", "Author", ["Course Creator"])
		cls.moderator = cls._create_user(f"period-mod-{run}@example.com", "Max", "Moderator", ["Moderator"])
		cls.learner = cls._create_user(f"period-learner-{run}@example.com", "Lea", "Learner", ["LMS Student"])
		cls.visitor = cls._create_user(f"period-visitor-{run}@example.com", "Vic", "Visitor", ["LMS Student"])

		title = f"Course by period {run}"
		cls.course = cls._create_course(title, instructor=cls.author.name)
		chapter = cls._create_chapter(f"{title} chapter", cls.course.name)
		cls._create_chapter_reference(cls.course.name, chapter.name)
		cls.lesson = cls._create_lesson(f"{title} lesson", chapter.name, cls.course.name)
		cls._create_lesson_reference(chapter.name, cls.lesson.name)
		cls.enrollment = cls._create_enrollment(cls.learner.name, cls.course.name)

	def period(self, start=None, end=None):
		frappe.db.set_value(
			"LMS Enrollment",
			self.enrollment.name,
			{
				"access_from": add_days(nowdate(), start) if start is not None else None,
				"access_valid_till": add_days(nowdate(), end) if end is not None else None,
			},
		)

	def lesson_opens(self, user):
		frappe.set_user(user)
		try:
			# A closed lesson answers with its title at most, never with its text.
			return "simple content" in str((get_lesson(self.course.name, 1, 1) or {}).get("content"))
		finally:
			frappe.set_user("Administrator")

	def reason(self, user):
		return get_course_access(self.course.name, user)["reason"]

	def test_the_authors_of_the_course_always_pass(self):
		for user in (self.author.name, self.moderator.name):
			with self.subTest(user=user):
				self.assertEqual(self.reason(user), "moderator")
				self.assertTrue(self.lesson_opens(user))

	def test_the_answer_is_about_the_person_asked_not_the_one_who_asks(self):
		frappe.set_user(self.moderator.name)
		try:
			self.assertEqual(self.reason(self.visitor.name), "not_enrolled")
		finally:
			frappe.set_user("Administrator")

	def test_the_lesson_opens_while_the_period_runs(self):
		for start, end in ((None, None), (-1, 1), (0, 0)):
			with self.subTest(start=start, end=end):
				self.period(start, end)
				self.assertEqual(self.reason(self.learner.name), "enrolled")
				self.assertTrue(self.lesson_opens(self.learner.name))

	def test_the_lesson_is_closed_before_and_after_the_period(self):
		for start, end, why in ((2, 30, "not_started"), (-30, -1, "expired")):
			with self.subTest(why=why):
				self.period(start, end)
				self.assertEqual(self.reason(self.learner.name), why)
				self.assertFalse(self.lesson_opens(self.learner.name))

	def test_a_person_who_is_not_enrolled_does_not_read_it(self):
		self.assertEqual(self.reason(self.visitor.name), "not_enrolled")
		self.assertFalse(self.lesson_opens(self.visitor.name))
		self.assertEqual(self.reason("Guest"), "guest")
