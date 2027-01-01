# //// Neoffice — added file (no upstream equivalent): the base course on the home of the customers' employees.
import time
from unittest.mock import patch

import frappe

from lms.lms import neoffice_base_course as bc
from lms.lms import neoffice_enter as ne
from lms.lms.test_helpers import BaseTestUtils

HOST = "example.neoffice.me"
OTHER = "exemple.neoffice.me"
SECRET = "test-secret-for-example-0123456789abcdef"
OTHER_SECRET = "test-secret-for-other-0123456789abcdef"
JEAN = "jean.dupont@client-example.ch"


def claims(purpose=bc.MINE_PURPOSE, iss=HOST, sub=JEAN):
	now = int(time.time())
	return {
		"v": 1,
		"purpose": purpose,
		"iss": iss,
		"sub": sub,
		"name": "Jean Dupont",
		"customer": "Example SA",
		"iat": now,
		"exp": now + 60,
		"jti": frappe.generate_hash(length=32),
	}


def my_standing(token):
	"""The endpoint without its rate limiter, which reads the request instead of the arguments."""
	return bc.my_standing.__wrapped__(token)


class TestBaseCourse(BaseTestUtils):
	def setUp(self):
		super().setUp()
		frappe.conf["neoffice_lms_instance_secrets"] = {HOST: SECRET, OTHER: OTHER_SECRET}
		frappe.local.response = frappe._dict()
		frappe.db.delete("Neoffice External Learner", {"instance": ["in", [HOST, OTHER]]})
		bc.setup_custom_fields()
		frappe.clear_cache(doctype=bc.SETTINGS)
		self._create_user("frappe@example.com", "Frappe", "Admin", ["Moderator", "Course Creator"])
		self.course = self._create_course(title="Neoffice Base Course").name
		self.lessons = []
		for chapter_number in (1, 2):
			chapter = self._create_chapter(f"Base chapter {chapter_number}", self.course)
			self._create_chapter_reference(self.course, chapter.name, idx=chapter_number)
			for position in (1, 2):
				self.lessons.append(self.add_lesson(chapter.name, chapter_number, position))
		frappe.db.set_single_value(bc.SETTINGS, bc.SETTING, self.course)

	def tearDown(self):
		frappe.conf.pop("neoffice_lms_instance_secrets", None)
		super().tearDown()
		frappe.clear_cache(doctype=bc.SETTINGS)

	def add_lesson(self, chapter, chapter_number, position):
		lesson = self._create_lesson(f"Base lesson {chapter_number}.{position}", chapter, self.course).name
		reference = self._create_lesson_reference(chapter, lesson)
		frappe.db.set_value("Lesson Reference", reference.name, "idx", position)
		return lesson

	def jean_comes(self, follows=True, done=()):
		"""Jean opens the courses from the instance; he joins the base course and did these lessons."""
		user = ne.ensure_learner(ne.verify_token(ne.sign_token(SECRET, claims(ne.PURPOSE))))
		if follows:
			self._create_enrollment(user, self.course)
		for index in done:
			self.did(user, self.lessons[index])
		return user

	def did(self, user, lesson, status="Complete"):
		frappe.get_doc(
			{
				"doctype": "LMS Course Progress",
				"name": frappe.generate_hash(length=10),
				"member": user,
				"course": self.course,
				"lesson": lesson,
				"status": status,
			}
		).db_insert()

	def test_a_person_who_never_came_reads_the_course_from_its_start_and_gets_no_account(self):
		accounts = frappe.db.count("User")
		self.assertEqual(
			bc.standing_of(HOST, JEAN),
			{
				"title": "Neoffice Base Course",
				"path": f"/lms/courses/{self.course}",
				"lessons": 4,
				"done": 0,
				"at": 1,
				"finished": False,
			},
		)
		self.assertEqual(frappe.db.count("User"), accounts)
		self.assertFalse(frappe.db.exists("Neoffice External Learner", {"instance": HOST}))

	def test_no_course_named_or_not_published_yet_is_no_course(self):
		frappe.db.set_value("LMS Course", self.course, "published", 0)
		self.assertIsNone(bc.standing_of(HOST, JEAN))
		frappe.db.set_value("LMS Course", self.course, "published", 1)
		frappe.db.set_single_value(bc.SETTINGS, bc.SETTING, None)
		self.assertIsNone(bc.standing_of(HOST, JEAN))

	def test_who_entered_without_joining_is_led_to_the_page_of_the_course(self):
		self.jean_comes(follows=False)
		self.assertEqual(bc.standing_of(HOST, JEAN)["path"], f"/lms/courses/{self.course}")

	def test_who_follows_it_is_led_to_the_first_lesson_not_done(self):
		user = self.jean_comes(done=(0, 1))
		self.did(user, self.lessons[2], status="Partially Complete")
		standing = bc.standing_of(HOST, JEAN)
		self.assertEqual((standing["done"], standing["lessons"], standing["finished"]), (2, 4, False))
		self.assertEqual(standing["at"], 3)
		self.assertEqual(standing["path"], f"/lms/courses/{self.course}/learn/2-1")
		self.did(user, self.lessons[3])
		self.assertEqual(bc.standing_of(HOST, JEAN)["path"], f"/lms/courses/{self.course}/learn/2-1")

	def test_a_lesson_added_before_those_already_done_is_the_one_it_says(self):
		"""The lesson it names is the one its path opens, not the number of those done plus one."""
		self.jean_comes(done=(1, 2))
		standing = bc.standing_of(HOST, JEAN)
		self.assertEqual((standing["done"], standing["at"]), (2, 1))
		self.assertEqual(standing["path"], f"/lms/courses/{self.course}/learn/1-1")

	def test_a_title_is_read_as_it_was_written(self):
		frappe.db.set_value("LMS Course", self.course, "title", "Sales &lt; 1 hour &amp; more")
		self.assertEqual(bc.standing_of(HOST, JEAN)["title"], "Sales < 1 hour & more")

	def test_every_lesson_done_is_finished(self):
		self.jean_comes(done=(0, 1, 2, 3))
		standing = bc.standing_of(HOST, JEAN)
		self.assertEqual((standing["done"], standing["finished"]), (4, True))

	def test_a_lesson_added_later_does_not_call_back_whoever_holds_the_certificate(self):
		user = self.jean_comes(done=(0, 1, 2))
		self.assertFalse(bc.standing_of(HOST, JEAN)["finished"])
		frappe.get_doc(
			{
				"doctype": "LMS Certificate",
				"name": frappe.generate_hash(length=10),
				"member": user,
				"course": self.course,
			}
		).db_insert()
		self.assertTrue(bc.standing_of(HOST, JEAN)["finished"])

	def test_who_the_door_refuses_is_shown_no_course(self):
		self.jean_comes()
		learner = {"instance": HOST, "learner_email": JEAN}
		frappe.db.set_value("Neoffice External Learner", learner, {"enabled": 0, "left_instance": 0})
		self.assertIsNone(bc.standing_of(HOST, JEAN))
		# switched off by the instance: their next entry switches them back on
		frappe.db.set_value("Neoffice External Learner", learner, {"enabled": 0, "left_instance": 1})
		self.assertTrue(bc.standing_of(HOST, JEAN))
		frappe.db.set_value(
			"Neoffice External Learner", learner, {"enabled": 1, "access_valid_till": "2020-01-01"}
		)
		self.assertIsNone(bc.standing_of(HOST, JEAN))

	def test_an_instance_reads_its_own_people_only(self):
		self.jean_comes(done=(0, 1))
		answer = my_standing(ne.sign_token(SECRET, claims()))
		self.assertEqual((answer["ok"], answer["course"]["done"]), (True, 2))
		# the same address signed by another instance is another person
		answer = my_standing(ne.sign_token(OTHER_SECRET, claims(iss=OTHER)))
		self.assertEqual((answer["ok"], answer["course"]["done"]), (True, 0))
		self.assertEqual(my_standing(ne.sign_token(SECRET, claims(iss=OTHER))), {"ok": False})
		self.assertEqual(frappe.local.response["http_status_code"], 403)

	def test_the_other_tokens_read_nothing_and_this_one_opens_nothing(self):
		for purpose in (ne.PURPOSE, ne.LEAVE_PURPOSE, "lms-team", None):
			self.assertEqual(my_standing(ne.sign_token(SECRET, claims(purpose))), {"ok": False}, purpose)
		token = ne.sign_token(SECRET, claims())
		with self.assertRaises(ne.EnterRefused):
			ne.verify_token(token)
		self.assertEqual(ne.leave.__wrapped__(token), {"ok": False})

	def test_forged_garbage_and_replayed_tokens_get_nothing(self):
		for token in (ne.sign_token("not-the-secret", claims()), "garbage", None):
			self.assertEqual(my_standing(token), {"ok": False})
		token = ne.sign_token(SECRET, claims())
		self.assertTrue(my_standing(token)["ok"])
		self.assertEqual(my_standing(token), {"ok": False})

	def test_the_setting_exists_only_where_the_customers_come(self):
		frappe.conf.pop("neoffice_lms_instance_secrets")
		with (
			patch.object(frappe, "get_hooks", return_value=[]),
			patch.object(bc, "create_custom_fields") as made,
		):
			bc.setup_custom_fields()
			made.assert_not_called()
			frappe.conf["neoffice_lms_instance_secrets"] = {HOST: SECRET}
			bc.setup_custom_fields()
			made.assert_called_once()

	def test_a_site_without_the_setting_has_no_base_course(self):
		frappe.db.delete("Custom Field", {"dt": bc.SETTINGS, "fieldname": bc.SETTING})
		frappe.clear_cache(doctype=bc.SETTINGS)
		self.assertIsNone(bc.standing_of(HOST, JEAN))
