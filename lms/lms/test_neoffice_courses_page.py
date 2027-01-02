# //// Neoffice — added file (no upstream equivalent): the public courses page, its switch, its
# //// menu entry and the guard of the SPA (maintenance#1860). Modelled on the careers page tests of
# //// hrms (TestThePageAndTheMenu): one truth table, then each consequence of it.
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import cint

from lms.lms import neoffice_commerce as commerce
from lms.www import nos_formations, our_courses
from lms.www._lms import get_context as spa_context

URL = commerce.COURSES_URL
LEGACY = commerce.LEGACY_COURSES_URL


def _menu_urls():
	return [r.url for r in frappe.get_doc("Website Settings").get("top_bar_items") or []]


def _clear_menu_of_the_courses():
	settings = frappe.get_doc("Website Settings")
	for row in [r for r in settings.get("top_bar_items") or [] if r.url in (URL, LEGACY)]:
		settings.remove(row)
	settings.flags.ignore_permissions = True
	settings.save(ignore_permissions=True)


def _set_switch(value):
	frappe.db.set_single_value("LMS Settings", "neo_show_on_website", value)


def _published(count):
	return patch("frappe.db.count", return_value=count)


class CoursesPageTestCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()


class TestTheRule(CoursesPageTestCase):
	def test_the_page_is_shown_only_with_the_switch_and_a_published_course(self):
		cases = [
			(1, 3, True),
			(1, 0, False),
			(0, 3, False),
			(0, 0, False),
		]
		for switch, published, expected in cases:
			_set_switch(switch)
			with _published(published):
				self.assertEqual(commerce.showing_courses(), expected, (switch, published))

	def test_the_state_says_why_the_page_is_hidden(self):
		_set_switch(1)
		with _published(0):
			state = commerce.courses_page_state()
		self.assertTrue(state["enabled"])
		self.assertFalse(state["open"])
		self.assertEqual(state["published"], 0)
		self.assertTrue(state["url"].endswith(URL))

		_set_switch(0)
		with _published(2):
			state = commerce.courses_page_state()
		self.assertFalse(state["enabled"])
		self.assertFalse(state["open"])
		self.assertEqual(state["published"], 2)

	def test_the_settings_form_receives_the_state_when_it_opens(self):
		_set_switch(1)
		doc = frappe.get_single("LMS Settings")
		doc.run_method("onload")
		state = doc.get("__onload").get("courses_page")
		self.assertIn("published", state)
		self.assertIn("enabled", state)

	def test_the_status_line_and_the_words_of_the_page_are_under_the_switch_and_the_videos_follow_them(self):
		fields = {f["fieldname"]: f for f in commerce.SETTINGS_FIELDS["LMS Settings"]}
		self.assertEqual(fields["neo_page_status"]["fieldtype"], "HTML")
		self.assertEqual(fields["neo_page_status"]["insert_after"], "neo_show_on_website")
		self.assertEqual(fields["neo_courses_title"]["insert_after"], "neo_page_status")
		self.assertEqual(fields["neo_courses_intro"]["insert_after"], "neo_courses_title")
		self.assertEqual(fields["neo_video_section"]["insert_after"], "neo_courses_intro")


class TestTheGuardOfTheSpa(CoursesPageTestCase):
	"""/lms serves the first course being created, the learners and the apps' entries: only a guest is refused."""

	def refused(self, app_path, user="Guest", guest_access=1, shown=False):
		frappe.set_user(user)
		frappe.db.set_single_value("LMS Settings", "allow_guest_access", guest_access)
		with patch.object(commerce, "showing_courses", return_value=shown):
			return commerce.guest_gets_page_not_found(app_path)

	def test_a_guest_is_refused_on_the_home_and_the_list_of_a_site_with_no_course(self):
		for app_path in (None, "", "courses", "courses/", "/courses"):
			self.assertTrue(self.refused(app_path), app_path)

	def test_a_guest_sees_the_list_when_the_site_shows_its_courses(self):
		for app_path in (None, "courses"):
			self.assertFalse(self.refused(app_path, shown=True), app_path)

	def test_a_signed_in_user_is_never_refused(self):
		for app_path in (None, "courses", "courses/new/edit"):
			self.assertFalse(self.refused(app_path, user="Administrator"), app_path)

	def test_a_deeper_address_is_a_deliberate_link_and_is_left_alone(self):
		for app_path in ("courses/some-course", "courses/some-course/learn/1.1", "batches", "programs"):
			self.assertFalse(self.refused(app_path), app_path)

	def test_a_site_without_guest_access_keeps_its_sign_in_redirect(self):
		# the SPA sends a guest to /login by itself; a 404 would take that from an invited learner
		self.assertFalse(self.refused("courses", guest_access=0))

	def test_the_spa_answers_page_not_found_to_a_guest_and_serves_a_signed_in_user(self):
		frappe.db.set_single_value("LMS Settings", "allow_guest_access", 1)
		frappe.form_dict.app_path = "courses"
		with (
			patch.object(commerce, "showing_courses", return_value=False),
			patch("lms.www._lms.get_boot", return_value=frappe._dict()),
			patch("lms.www._lms.capture"),
		):
			frappe.set_user("Guest")
			with self.assertRaises(frappe.DoesNotExistError):
				spa_context()
			frappe.set_user("Administrator")
			context = spa_context()
		self.assertIn("meta", context)
		frappe.form_dict.pop("app_path", None)


class TestThePublicPage(CoursesPageTestCase):
	def test_the_page_answers_page_not_found_when_the_site_does_not_show_its_courses(self):
		with patch.object(our_courses, "showing_courses", return_value=False):
			with self.assertRaises(frappe.DoesNotExistError):
				our_courses.get_context(frappe._dict())

	def test_the_page_lists_the_courses_when_the_site_shows_them(self):
		with patch.object(our_courses, "showing_courses", return_value=True):
			context = our_courses.get_context(frappe._dict())
		published = frappe.db.count("LMS Course", {"published": 1})
		self.assertEqual(len(context.courses) + bool(context.lead), published)

	def test_the_category_filter_is_read_from_the_english_parameter(self):
		frappe.form_dict.category = "No such category"
		try:
			with patch.object(our_courses, "showing_courses", return_value=True):
				context = our_courses.get_context(frappe._dict())
			self.assertIsNone(context.chosen_category)
		finally:
			frappe.form_dict.pop("category", None)

	def test_the_template_leads_to_the_new_address_only(self):
		html = (Path(our_courses.__file__).parent / "our-courses.html").read_text()
		page = html.split("#}", 1)[1]  # the header comment names the former address on purpose
		self.assertNotIn(LEGACY, page)
		self.assertNotIn("?categorie=", page)
		self.assertIn(f'href="{URL}?category=', page)


class TestThePageFitsAnyHouse(CoursesPageTestCase):
	"""It was written for a yoga studio, in our own cream, clay and Georgia, and every site showed that (2027-01-02)."""

	def source(self):
		return (Path(our_courses.__file__).parent / "our-courses.html").read_text()

	def card(self, **facts):
		return frappe._dict(
			{"name": "one", "title": "One", "lms_url": "/lms/courses/one", "facts": [], "offers": [], **facts}
		)

	def context(self, courses, **settings):
		stored = frappe._dict(settings)
		with (
			patch.object(our_courses, "showing_courses", return_value=True),
			patch.object(our_courses, "_courses", return_value=courses),
			patch.object(our_courses, "base_course", return_value="base"),
			patch.object(our_courses.frappe, "get_cached_doc", return_value=stored),
		):
			return our_courses.get_context(frappe._dict())

	def drawn(self, courses, **context):
		source = self.source().replace('{% extends "templates/web.html" %}', "").replace("{{ super() }}", "")
		return frappe.render_template(source, {**self.context(courses), **context})

	def test_it_says_neutral_words_or_those_of_the_house(self):
		plain = self.context([self.card()])
		self.assertEqual(plain.title, frappe._("Our courses"))
		self.assertEqual(plain.page_header_title, plain.title)
		own = self.context([self.card()], neo_courses_title="  Nos ateliers ", neo_courses_intro="Le bois.")
		self.assertEqual((own.title, own.introduction), ("Nos ateliers", "Le bois."))
		self.assertEqual((own.page_header_title, own.page_header_subtitle), ("Nos ateliers", "Le bois."))

	def test_no_trade_no_face_and_no_ground_is_written_in_the_page(self):
		page = self.source().split("#}", 1)[1]
		for written in ('Yoga"', "Practise", "Filmed sessions", "Georgia", "Helvetica", "#FAF3EA", "#D68A59"):
			self.assertNotIn(written, page)
		for face in re.findall(r"font-family:([^;]+);", page):
			self.assertTrue(face.strip().startswith("var(--"), face)
		for variable in (
			"--text-color",
			"--surface-color",
			"--btn-primary",
			"--radius",
			"--body-font",
			"--heading-font",
		):
			self.assertIn(f"var({variable}", page)

	def test_a_price_is_said_in_words_no_other_app_reads_its_own_way(self):
		"""On a real site a free course was « Libre », a free slot, and a price « à partir du CHF 95 », a date."""
		controller = Path(our_courses.__file__).read_text()
		self.assertNotIn('_("Free")', controller)
		self.assertNotIn('_("from {0}")', controller)

	def test_a_course_announced_is_neither_free_nor_for_sale(self):
		with (
			patch.object(our_courses, "offers_for", return_value=[{"price": 95, "months": 0, "route": "/x"}]),
			patch("frappe.db.count", return_value=0),
		):
			for paid in (0, 1):
				row = frappe._dict(name="x", title="X", paid_course=paid, course_price=95, upcoming=1)
				our_courses._dress(row)
				said = (row.price_label, row.shop_url, row.offers)
				self.assertEqual(said, (frappe._("Upcoming"), None, []))

	def test_the_words_of_the_house_are_escaped_once(self):
		stored = {"neo_courses_title": "bois &amp; <b>cuir</b>", "neo_courses_intro": "1 &lt; 2"}
		context = self.context([self.card()], **stored)
		self.assertEqual((context.title, context.introduction), ("bois & <b>cuir</b>", "1 < 2"))
		self.assertIn("bois &amp; &lt;b&gt;cuir", self.drawn([self.card()], title=context.title))

	def test_a_picture_that_does_not_load_leaves_its_place_to_what_stands_for_it(self):
		page = self.drawn([self.card(image="/files/gone.jpg")])
		picture = page[page.index('<a class="nc-picture"') :].split("</a>")[0]
		self.assertIn("nc-picture--none", picture)
		self.assertIn("<svg", picture)

	def test_the_title_is_written_once(self):
		course = self.card()
		self.assertEqual(self.drawn([course]).count("<h1"), 1)
		self.assertNotIn("<h1", self.drawn([course], band_prints_title=1), "the band of the site prints it")

	def test_one_course_is_shown_wide_and_among_several_the_base_or_the_featured_one(self):
		one, two, base = self.card(name="a"), self.card(name="b"), self.card(name="base")
		featured = self.card(name="c", featured=1)
		self.assertIs(self.context([one]).lead, one)
		self.assertIsNone(self.context([one, two]).lead)
		self.assertIs(self.context([one, featured]).lead, featured)
		context = self.context([one, featured, base])
		self.assertIs(context.lead, base)
		self.assertEqual(context.courses, [one, featured])

	def test_a_category_is_offered_only_when_a_course_carries_it(self):
		courses = [
			self.card(category="Wood"),
			self.card(category="Clay"),
			self.card(category="Wood"),
			self.card(),
		]
		self.assertEqual(
			self.context(courses).categories, [{"name": "Clay", "count": 1}, {"name": "Wood", "count": 2}]
		)
		frappe.form_dict.category = "Clay"
		try:
			self.assertIs(self.context(courses).lead, courses[1])
		finally:
			frappe.form_dict.pop("category", None)

	def test_what_an_author_types_is_text_never_markup(self):
		hostile = "<script>alert(1)</script>"
		course = self.card(title=hostile, short_introduction=hostile, category=hostile, image='"><img src=x>')
		self.assertNotIn(hostile, self.drawn([course, self.card(**course)]))
		self.assertNotIn("<img src=x>", self.drawn([course]))

	def test_the_price_is_the_one_that_will_be_paid(self):
		offers = [
			{"months": 3, "price": 95, "route": "/three"},
			{"months": 12, "price": 180, "route": "/year"},
		]
		paid = {"paid_course": 1, "course_price": 500, "currency": "CHF"}

		def dressed(found, **facts):
			row = self.card(**facts)
			with patch.object(our_courses, "offers_for", return_value=[dict(one) for one in found]):
				our_courses._dress(row)
			return row

		self.assertEqual(dressed([]).price_label, frappe._("Free of charge"))
		several = dressed(offers, **paid)
		self.assertIn("CHF 95.–", several.price_label)
		self.assertEqual([one["price_label"] for one in several.offers], ["CHF 95.–", "CHF 180.–"])
		self.assertIsNone(several.shop_url, "a single button cannot carry a choice")
		alone = dressed(offers[1:], **paid)
		self.assertEqual((alone.price_label, alone.shop_url, alone.offers), ("CHF 180.–", "/year", []))
		self.assertEqual(dressed([], **paid).price_label, "CHF 500.–")


class TestTheFormerAddress(CoursesPageTestCase):
	def redirect_of(self, **parameters):
		frappe.form_dict.update(parameters)
		try:
			with patch.object(frappe.local, "request", None, create=True):
				with self.assertRaises(frappe.Redirect) as raised:
					nos_formations.get_context(frappe._dict())
			self.last_status = raised.exception.http_status_code
			return frappe.local.flags.redirect_location
		finally:
			for key in parameters:
				frappe.form_dict.pop(key, None)

	def test_it_leads_to_the_new_address(self):
		self.assertEqual(self.redirect_of(), URL)

	def test_the_category_keeps_its_value_under_the_new_name(self):
		self.assertEqual(self.redirect_of(categorie="Hatha Yoga"), f"{URL}?category=Hatha+Yoga")

	def test_any_other_parameter_travels_with_it(self):
		self.assertEqual(self.redirect_of(utm_source="mail"), f"{URL}?utm_source=mail")

	def test_the_old_import_path_of_the_rule_still_works(self):
		# the theme's website_features.sync_all imported it from here before it moved
		self.assertIs(nos_formations.showing_courses, commerce.showing_courses)

	def test_the_address_is_a_permanent_redirect(self):
		self.redirect_of()
		self.assertEqual(self.last_status, 301)


class TestTheMenuOfTheSiteFollowsThePage(CoursesPageTestCase):
	"""On a site whose menu Builder keeps (Site Menu), the entry went to a copy no visitor sees (2027-01-02)."""

	def setUp(self):
		super().setUp()
		_clear_menu_of_the_courses()

	def asked(self, shown, answers=True, owner_page=False):
		follow = Mock(return_value=answers)
		with (
			patch.dict(sys.modules, {"builder.site_menu.app_entries": SimpleNamespace(follow=follow)}),
			patch.object(commerce, "showing_courses", return_value=shown),
			patch.object(commerce, "_a_page_of_the_site_has_the_route", return_value=owner_page),
		):
			commerce.sync_courses_link()
		return follow

	def test_the_entry_is_put_in_the_menu_visitors_see(self):
		follow = self.asked(shown=True)
		follow.assert_called_once()
		self.assertEqual((follow.call_args.args[0], follow.call_args.args[2]), (URL, True))
		self.assertEqual(follow.call_args.kwargs, {"replaces": LEGACY})
		self.assertNotIn(URL, _menu_urls(), "its copy is Builder's to write")

	def test_it_leaves_the_menu_when_the_page_closes(self):
		self.assertEqual(self.asked(shown=False).call_args.args[2], False)

	def test_a_page_of_the_owner_at_the_former_address_keeps_its_entry(self):
		self.assertEqual(self.asked(shown=True, owner_page=True).call_args.kwargs, {"replaces": None})

	def test_a_site_without_such_a_menu_keeps_the_top_bar(self):
		self.asked(shown=True, answers=False)
		self.assertIn(URL, _menu_urls())


class TestTheMenuFollowsThePage(CoursesPageTestCase):
	def setUp(self):
		super().setUp()
		_clear_menu_of_the_courses()
		# a site without a menu of its own: the top bar is what its visitors see
		without = patch.object(commerce, "_the_menu_of_the_site_follows", return_value=False, create=True)
		without.start()
		self.addCleanup(without.stop)

	def test_the_entry_is_put_when_the_page_is_shown_and_removed_when_it_is_not(self):
		with patch.object(commerce, "showing_courses", return_value=True):
			commerce.sync_courses_link()
		self.assertEqual(_menu_urls().count(URL), 1)

		with patch.object(commerce, "showing_courses", return_value=True):
			commerce.sync_courses_link()
		self.assertEqual(_menu_urls().count(URL), 1, "idempotent")

		with patch.object(commerce, "showing_courses", return_value=False):
			commerce.sync_courses_link()
		self.assertNotIn(URL, _menu_urls())

	def test_the_entry_that_led_to_the_former_address_is_moved_and_keeps_its_label(self):
		settings = frappe.get_doc("Website Settings")
		settings.append("top_bar_items", {"label": "Nos cours maison", "url": LEGACY})
		settings.flags.ignore_permissions = True
		settings.save(ignore_permissions=True)

		with patch.object(commerce, "showing_courses", return_value=True):
			commerce.sync_courses_link()
		rows = [r for r in frappe.get_doc("Website Settings").top_bar_items if r.url in (URL, LEGACY)]
		self.assertEqual([(r.url, r.label) for r in rows], [(URL, "Nos cours maison")])

	def test_the_former_entry_goes_when_the_page_is_hidden(self):
		settings = frappe.get_doc("Website Settings")
		settings.append("top_bar_items", {"label": "Nos formations", "url": LEGACY})
		settings.flags.ignore_permissions = True
		settings.save(ignore_permissions=True)

		with patch.object(commerce, "showing_courses", return_value=False):
			commerce.sync_courses_link()
		self.assertNotIn(LEGACY, _menu_urls())
		self.assertNotIn(URL, _menu_urls())

	def test_an_entry_that_leads_to_a_page_of_the_owner_is_not_moved(self):
		# a customer's own « Nos formations » page (Web Page) with its entry in their menu: not ours to move
		page = frappe.get_doc(
			{
				"doctype": "Web Page",
				"title": "Nos formations owner page test",
				"route": "nos-formations",
				"published": 0,
				"content_type": "Rich Text",
				"main_section": "<p>Their page</p>",
			}
		).insert(ignore_permissions=True)
		self.assertEqual(page.route, "nos-formations")
		settings = frappe.get_doc("Website Settings")
		settings.append("top_bar_items", {"label": "Nos formations", "url": LEGACY})
		settings.flags.ignore_permissions = True
		settings.save(ignore_permissions=True)

		with patch.object(commerce, "showing_courses", return_value=True):
			commerce.sync_courses_link()
		urls = _menu_urls()
		self.assertIn(LEGACY, urls, "their entry stays where it was")
		self.assertEqual(urls.count(URL), 1, "ours is added beside it")

	def test_both_entries_at_once_leave_the_new_one_only(self):
		settings = frappe.get_doc("Website Settings")
		settings.append("top_bar_items", {"label": "Nos formations", "url": LEGACY})
		settings.append("top_bar_items", {"label": "Our courses", "url": URL})
		settings.flags.ignore_permissions = True
		settings.save(ignore_permissions=True)

		with patch.object(commerce, "showing_courses", return_value=True):
			commerce.sync_courses_link()
		urls = _menu_urls()
		self.assertEqual((urls.count(URL), urls.count(LEGACY)), (1, 0))


class TestThePublicationMovesTheMenu(CoursesPageTestCase):
	def test_publishing_or_withdrawing_a_course_syncs_the_menu(self):
		with patch.object(commerce, "sync_courses_menu") as sync:
			commerce.course_saved(frappe._dict(has_value_changed=lambda field: field == "published"))
			sync.assert_called_once()

	def test_saving_a_course_without_touching_its_publication_does_not(self):
		with patch.object(commerce, "sync_courses_menu") as sync:
			commerce.course_saved(frappe._dict(has_value_changed=lambda field: False))
			sync.assert_not_called()

	def test_deleting_a_published_course_syncs_the_menu_once_it_is_gone(self):
		with patch("frappe.enqueue") as enqueue:
			commerce.course_trashed(frappe._dict(published=1))
			enqueue.assert_called_once()
			args, kwargs = enqueue.call_args
			self.assertEqual(args[0], "lms.lms.neoffice_commerce.sync_courses_menu")
			self.assertTrue(kwargs["enqueue_after_commit"])

	def test_deleting_a_draft_leaves_the_menu_alone(self):
		with patch("frappe.enqueue") as enqueue:
			commerce.course_trashed(frappe._dict(published=0))
			enqueue.assert_not_called()

	def test_a_menu_that_cannot_be_written_never_stops_the_publication(self):
		frappe.flags.mute_messages = False
		with (
			patch.object(commerce, "sync_courses_link", side_effect=RuntimeError("boom")),
			patch("frappe.log_error") as log_error,
		):
			commerce.sync_courses_menu()
		log_error.assert_called_once()
		self.assertEqual(log_error.call_args.args[0], "Courses page: menu entry not synced")
		self.assertFalse(frappe.flags.mute_messages, "the messages are given back")

	def test_the_menu_sync_announces_nothing(self):
		def noisy():
			frappe.msgprint("Website cache cleared. Refresh your pages to see changes.", alert=True)

		frappe.flags.mute_messages = False
		frappe.local.message_log = []
		with patch.object(commerce, "sync_courses_link", side_effect=noisy):
			commerce.sync_courses_menu()
		self.assertEqual(frappe.local.message_log, [])

	def test_the_hooks_are_wired(self):
		# an upstream merge rewrites hooks.py: this fails loudly if it drops one of ours
		events = frappe.get_hooks("doc_events")
		course = events["LMS Course"]
		self.assertIn("lms.lms.neoffice_commerce.course_saved", course["on_update"])
		self.assertIn("lms.lms.telemetry.course_saved", course["on_update"])
		self.assertIn("lms.lms.neoffice_commerce.course_trashed", _as_list(course["on_trash"]))
		settings = events["LMS Settings"]
		self.assertIn("lms.lms.neoffice_commerce.sync_courses_link", settings["on_update"])
		self.assertIn("lms.lms.neoffice_commerce.settings_onload", _as_list(settings["onload"]))
		daily = frappe.get_hooks("scheduler_events")["daily"]
		self.assertIn("lms.lms.neoffice_commerce.sync_courses_menu", daily)


def _as_list(value):
	return value if isinstance(value, list) else [value]


class TestTheSwitchOfAnExistingSite(CoursesPageTestCase):
	"""A Single that already exists does not take the `default` of a field added later (measured on osiris)."""

	def forget_the_switch(self):
		frappe.db.delete("Singles", {"doctype": "LMS Settings", "field": "neo_show_on_website"})

	def test_a_site_with_a_published_course_keeps_showing_it(self):
		self.forget_the_switch()
		with _published(2):
			commerce._switch_on_where_there_are_courses()
		self.assertEqual(
			cint(frappe.db.get_single_value("LMS Settings", "neo_show_on_website", cache=False)), 1
		)

	def test_a_site_with_no_published_course_stays_off(self):
		self.forget_the_switch()
		with _published(0):
			commerce._switch_on_where_there_are_courses()
		self.assertEqual(
			cint(frappe.db.get_single_value("LMS Settings", "neo_show_on_website", cache=False)), 0
		)

	def test_a_switch_the_owner_set_is_left_alone(self):
		# saved from the form, a Single keeps a row for every field, "0" included
		doc = frappe.get_single("LMS Settings")
		doc.neo_show_on_website = 0
		doc.save(ignore_permissions=True)
		with _published(5):
			commerce._switch_on_where_there_are_courses()
		self.assertEqual(
			cint(frappe.db.get_single_value("LMS Settings", "neo_show_on_website", cache=False)), 0
		)

	def test_the_migration_does_not_switch_the_page_back_on_each_time(self):
		self.forget_the_switch()
		with _published(2):
			commerce._switch_on_where_there_are_courses()
			_set_switch(0)  # the owner switches it off
			commerce._switch_on_where_there_are_courses()  # the next migrate
		self.assertEqual(
			cint(frappe.db.get_single_value("LMS Settings", "neo_show_on_website", cache=False)), 0
		)
