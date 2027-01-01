# //// Neoffice — added file (no upstream equivalent).
# //// The base course: the one a customer's employees follow before Neoservice trains them. The home of their own Neoffice
# //// shows it until it is finished (neoffice_theme.base_course); this site says which course it is and how far the person got.
# //// Plan: Obsidian Neoffice/Formations-LMS/37.
# //// At the merge: kept whole.
# Copyright (c) 2026, Neoffice and contributors
# For license information, please see license.txt

"""Which course is the base one, and where one person stands in it, for that person's own Neoffice.

The staff names the course in the desk, ``LMS Settings`` > « Base course »: the setting exists only on a site that answers to
instances (``serves_instances``), a customer's own LMS has no use for it. A course not published yet is nobody's: the answer is
``None`` and nothing shows on any home.

``my_standing`` is called by an instance, with the token it already signs for the entry (``purpose`` ``lms-mine``, the secret of
``neoffice_enter``), and answers for the one person the token names, of that instance only. It reads: a person who never came has
no account here, and asking does not make one.
"""

from html import unescape

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.rate_limiter import rate_limit
from frappe.utils import getdate, nowdate

from lms.lms import neoffice_enter
from lms.lms.utils import get_lms_route

MINE_PURPOSE = "lms-mine"
SETTINGS = "LMS Settings"
SETTING = "neo_base_course"
SETTINGS_FIELDS = {
	SETTINGS: [
		{
			"fieldname": "neo_base_section",
			"fieldtype": "Section Break",
			"label": "Courses of the customers",
			"insert_after": "neo_vod_token",
		},
		{
			"fieldname": SETTING,
			"fieldtype": "Link",
			"options": "LMS Course",
			"label": "Base course",
			"insert_after": "neo_base_section",
			"description": "Shown on the home page of each employee of a customer until they have finished it, once it is published.",
		},
	]
}


def serves_instances() -> bool:
	"""Whether this site is the one the customers' Neoffice come to: something here knows the secrets they sign with."""
	return bool(
		frappe.get_hooks("neoffice_lms_instance_secret") or frappe.conf.get("neoffice_lms_instance_secrets")
	)


def setup_custom_fields():
	"""``after_migrate``: the setting, where there are instances to answer to."""
	if serves_instances():
		create_custom_fields(SETTINGS_FIELDS, ignore_validate=True)


def base_course() -> str | None:
	"""The course the staff named, once published."""
	if not frappe.get_meta(SETTINGS).has_field(SETTING):
		return None
	course = frappe.db.get_single_value(SETTINGS, SETTING)
	return course if course and frappe.db.get_value("LMS Course", course, "published") else None


def lessons_of(course: str) -> list:
	"""``[{chapter, position, lesson}]``, in the order the learner follows them."""
	chapters, lessons = frappe.qb.DocType("Chapter Reference"), frappe.qb.DocType("Lesson Reference")
	return (
		frappe.qb.from_(chapters)
		.join(lessons)
		.on(lessons.parent == chapters.chapter)
		.select(chapters.idx.as_("chapter"), lessons.idx.as_("position"), lessons.lesson)
		.where(chapters.parent == course)
		.orderby(chapters.idx)
		.orderby(lessons.idx)
		.run(as_dict=True)
	)


def _shut_out(learner) -> bool:
	"""Whether the door would refuse this learner (``neoffice_enter.ensure_learner``): no use in showing them a course. One the
	instance itself switched off comes back with their next entry."""
	if not learner.enabled and not learner.left_instance:
		return True
	return bool(learner.access_valid_till and getdate(learner.access_valid_till) < getdate(nowdate()))


def standing_of(instance: str, email: str) -> dict | None:
	"""``{title, path, lessons, done, at, finished}`` for one person of one instance, None when there is no course for them.

	``path`` is where the button leads: the first lesson not done once the person follows the course - the rule that locks the
	lessons always leaves that one open -, the page of the course before, where they join it. ``at`` is the place of that lesson
	in the course, which is not ``done`` + 1 once a lesson is added before those already done.
	"""
	course = base_course()
	lessons = lessons_of(course) if course else []
	if not lessons:
		return None
	learner = frappe.db.get_value(
		"Neoffice External Learner",
		{"instance": instance, "learner_email": email},
		["user", "enabled", "left_instance", "access_valid_till"],
		as_dict=True,
	)
	if learner and _shut_out(learner):
		return None
	member = learner.user if learner else None
	followed = {"course": course, "member": member}
	done = (
		set(frappe.get_all("LMS Course Progress", {**followed, "status": "Complete"}, pluck="lesson"))
		if member
		else set()
	)
	left = [row for row in lessons if row.lesson not in done]
	# a lesson added later does not call back whoever holds the certificate
	finished = not left or bool(member and frappe.db.exists("LMS Certificate", followed))
	path = f"courses/{course}"
	if left and member and frappe.db.exists("LMS Enrollment", followed):
		path += f"/learn/{left[0].chapter}-{left[0].position}"
	return {
		"title": unescape(frappe.db.get_value("LMS Course", course, "title")),  # kept with « &lt; » for « < »
		"path": get_lms_route(path),
		"lessons": len(lessons),
		"done": len(lessons) - len(left),
		"at": lessons.index(left[0]) + 1 if left else len(lessons),
		"finished": finished,
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=120, seconds=60, ip_based=True)
def my_standing(t: str = None):  # permission-check: ok the signature of the instance is the right
	"""Where the person named by ``t`` stands in the base course: ``{"ok": true, "course": {…} or null}``."""
	frappe.db.savepoint(neoffice_enter.SAVEPOINT)  # the one a refusal goes back to
	signed = False
	try:
		claims = neoffice_enter.verify_token(t, purpose=MINE_PURPOSE)
		signed = True
		neoffice_enter.consume_once(claims["jti"], claims["exp"])
		frappe.local.response["http_status_code"] = 200
		return {"ok": True, "course": standing_of(claims["iss"], claims["sub"])}
	except neoffice_enter.EnterRefused as e:
		return neoffice_enter._refuse_call(e, t if (signed or e.signed) else None, what="standing")
	except Exception:
		return neoffice_enter._refuse_call(
			neoffice_enter.EnterRefused("unexpected error", detail=frappe.get_traceback()),
			t if signed else None,
			what="standing",
		)
