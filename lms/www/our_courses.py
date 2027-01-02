# //// Neoffice — added file (no upstream equivalent), 6cc84787 « page publique de
# //// présentation des formations », then 5cce6255, 43c00095, dbf971a0, 9061b8d1, 7a226d63.
# //// Controller of the public catalogue page. Upstream serves its catalogue from the SPA
# //// only, which a visitor with no account is not sent to and no search engine indexes.
# //// Moved from /nos-formations to /our-courses (every address is English, maintenance#1860);
# //// the old address is lms/www/nos_formations.py, a permanent redirect.
# //// 2027-01-02: one page for every trade. It was written for a yoga studio (its heading, its two
# //// sub-titles) and painted in our own cream, clay and Georgia: each site showed them, whatever it
# //// teaches and whatever its design. The words are neutral, or the owner's (LMS Settings), and the
# //// look is the site's own. At the merge: kept whole, there is no upstream file to reconcile; its
# //// template is lms/www/our-courses.html.
# Copyright (c) 2026, Neoffice and contributors
# For license information, please see license.txt

"""Public presentation page for the course catalogue.

Rendered live from the published courses, so adding a course updates the page
on its own: a hand-written page goes stale the first time the catalogue moves.

NOTE the file name: the route is /our-courses (hyphen) but a www controller
must be named with an UNDERSCORE, or Frappe never finds it and the template
renders with no context.
"""

from html import unescape

import frappe
from frappe import _
from frappe.utils import cint, flt, fmt_money, get_url

from lms.lms.neoffice_base_course import base_course
from lms.lms.neoffice_commerce import COURSES_URL, offers_for, showing_courses

no_cache = 1

FIELDS = (
	"name",
	"title",
	"short_introduction",
	"image",
	"paid_course",
	"course_price",
	"currency",
	"enable_certification",
	"category",
	"featured",
	"upcoming",
)


def get_context(context):
	context.no_cache = 1

	# The switch first: a house that sells no course shows no empty catalogue, as the shop does
	# with `Webshop Settings.enabled`.
	if not showing_courses():
		raise frappe.DoesNotExistError

	courses = _courses()
	chosen = (frappe.form_dict.get("category") or "").strip()
	context.categories = _categories(courses)
	context.chosen_category = chosen if chosen in {one["name"] for one in context.categories} else None
	shown = [c for c in courses if c.category == chosen] if context.chosen_category else courses
	context.all_label = _("All", context="Our courses")
	context.lead = _lead(shown)
	context.courses = [c for c in shown if c is not context.lead]

	# The owner's words when they wrote some. The band of the site's chrome, where a site has one,
	# draws the title, the introduction and the trail; the page prints them itself otherwise
	# (`band_prints_title`). Read from the document: the two settings arrive with a migrate.
	settings = frappe.get_cached_doc("LMS Settings")
	# stored with its entities as soon as it holds a tag, like what an author types (`_dress`): escaped once, by the template
	context.title = unescape(settings.get("neo_courses_title") or "").strip() or _("Our courses")
	context.introduction = unescape(settings.get("neo_courses_intro") or "").strip() or _(
		"Online courses, to follow when you like and at your own pace."
	)
	context.page_header_title = context.title
	context.page_header_subtitle = context.introduction
	context.metatags = {
		"title": context.title,
		"description": context.introduction,
		"og:type": "website",
		"og:url": get_url(COURSES_URL),
	}
	return context


def _categories(courses: list) -> list:
	"""``[{name, count}]`` of the categories the published courses carry, in alphabetical order.

	Never the doctype's own list: it still holds the demonstration ones of the LMS (« Web Development »,
	« Finance »), and a filter that gives nothing is a door painted on a wall.
	"""
	names = [c.category for c in courses if c.category]
	return [{"name": name, "count": names.count(name)} for name in sorted(set(names))]


def _lead(courses: list):
	"""The course shown wide at the top: the only one, the site's base course, or the one the owner featured."""
	if len(courses) == 1:
		return courses[0]
	base = base_course()
	return next((c for c in courses if c.name == base), None) or next(
		(c for c in courses if c.featured), None
	)


def _courses() -> list:
	"""The published courses with what their card says: those open today first, and the free ones among them."""
	rows = frappe.get_all(
		"LMS Course",
		filters={"published": 1},
		fields=list(FIELDS),
		order_by="upcoming asc, paid_course asc, course_price desc, title asc",
	)
	for row in rows:
		_dress(row)
	return rows


def _dress(row) -> None:
	# the LMS stores what an author types with its entities (« R&amp;D »): the template escapes, once
	row.title = unescape(row.title or "")
	row.short_introduction = unescape(row.short_introduction or "")
	lessons = frappe.db.count("Course Lesson", {"course": row.name})
	row.facts = [_("1 lesson") if lessons == 1 else _("{0} lessons").format(lessons)] if lessons else []
	row.lms_url = f"/lms/courses/{row.name}"
	row.shop_url = None
	row.offers = []
	# never the bare « Free » nor « from {0} »: another app of the site reads them as a free slot and a date
	row.price_label = _("Free of charge")

	if cint(row.upcoming):
		# announced, with nothing to follow or to buy yet: neither « Free of charge » nor a price is true today
		row.price_label = _("Upcoming")
	elif cint(row.paid_course):
		row.price_label = _price(row.course_price, row.currency)
		# One course can be sold in SEVERAL offers (three months, a year, for good). The price shown is
		# the one that will be paid, the article's, never `course_price`, which nothing keeps up to date
		# once the shop sells.
		offers = offers_for(row.name)
		for offer in offers:
			offer["access"] = _n_months(offer["months"]) if offer["months"] else _("Permanent access")
			offer["price_label"] = _price(offer["price"], row.currency)
		if len(offers) > 1:
			row.offers = offers
			row.price_label = _("from {0}", context="Price of a course").format(offers[0]["price_label"])
		elif offers:
			row.price_label = offers[0]["price_label"]
			row.shop_url = offers[0]["route"]
			row.facts.append(offers[0]["access"])

	if cint(row.enable_certification):
		row.facts.append(_("Certificate"))


def _price(amount, currency) -> str:
	"""« CHF 180.– », the convention of the Neoffice design system.

	fmt_money puts no symbol in front (CHF has none in the Currency doctype), and a round amount is
	written with a dash, not « .00 ».
	"""
	amount = flt(amount)
	cur = currency or "CHF"
	if amount == int(amount):
		return f"{cur} {int(amount)}.–"
	return f"{cur} {fmt_money(amount, precision=2)}"


def _n_months(months: int) -> str:
	if months % 12 == 0:
		years = months // 12
		if years == 1:
			return _("1 year of access")
		return _("{0} years of access").format(years)
	return _("{0} months of access").format(months)
