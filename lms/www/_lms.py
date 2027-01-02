import re

import frappe
import frappe.translate
from bs4 import BeautifulSoup
from frappe import _
from frappe.core.api.file import get_max_file_size
from frappe.translate import get_user_lang
from frappe.utils import get_system_timezone  # //// Neoffice — get_build_version: in texts_version
from frappe.utils.data import escape_html
from frappe.utils.telemetry import capture

from lms.lms.api import can_see_job
from lms.lms.neoffice_translations import texts_version  # //// Neoffice — see translations_version
from lms.lms.permissions import can_access_course, can_author_batch
from lms.lms.uploads import frappe_takes_upload_chunks
from lms.lms.utils import (
	get_lms_path,
	get_lms_route,
	resolve_text_direction,
	warn_if_lms_path_differs_from_routes,
)

no_cache = 1


def get_context():
	context = frappe._dict()
	context.boot = get_boot()

	app_path = frappe.form_dict.get("app_path")

	# //// Neoffice — a visitor with no account gets "page not found" on the SPA's home and list of
	# //// courses when the site shows no course (switch off in LMS Settings, or nothing published):
	# //// upstream serves an empty catalogue to anyone, and a site that sells no training does not
	# //// announce one (maintenance#1860). The same rule as /our-courses; a signed-in user is never
	# //// refused. At the merge: keep this block above the return of get_context.
	from lms.lms.neoffice_commerce import guest_gets_page_not_found

	if guest_gets_page_not_found(app_path):
		raise frappe.DoesNotExistError

	# //// Neoffice — a site that set no favicon and no name shows ours (neoffice_theme/home_screen.py), not upstream's mark
	# //// and « Frappe Learning ».
	favicon = (
		frappe.db.get_single_value("Website Settings", "favicon")
		or "/assets/neoffice_theme/icons/home_screen/lms/icon-96.png"
	)
	title = frappe.db.get_single_value("Website Settings", "app_name") or _("Learning")

	context.meta = get_meta(app_path, title, favicon)
	context.title = title
	context.favicon = favicon

	capture("active_site", "lms")
	return context


def get_boot():
	warn_if_lms_path_differs_from_routes()
	lang = get_user_lang()

	return frappe._dict(
		{
			"read_only_mode": frappe.flags.read_only,
			"csrf_token": frappe.sessions.get_csrf_token(),
			"max_file_size": get_max_file_size(),
			"frappe_takes_upload_chunks": frappe_takes_upload_chunks(),
			"site_name": frappe.local.site,
			"lms_path": get_lms_path(),
			"lang": lang,
			"text_direction": resolve_text_direction(lang),
			"translations_url": translations_url(),
			"translations_version": translations_version(),
			"date_format": frappe.get_system_settings("date_format"),
			"timezone": {"system": get_system_timezone()},
		}
	)


def translations_url() -> str:
	"""Where the page loads its UI translations from. Frappe's cached endpoint is newer than
	Frappe 16, so on 16 the app's own endpoint serves them."""
	# //// Neoffice — both helpers, not the first alone: `suite` puts a `get_boot_translations` of its own in Frappe 16, for its
	# //// pages. It has no version and no cache: every page of a course loaded 12 MB of texts again, 1.4 to 1.9 s each time.
	if hasattr(frappe.translate, "get_boot_translations") and hasattr(
		frappe.translate, "get_translation_version"
	):
		return "/api/method/frappe.translate.get_boot_translations"
	return "/api/method/lms.lms.api.get_translations"


def translations_version() -> str:
	"""The key the browser caches the translations under. Frappe 16 has no translation
	version, so the build version stands in."""
	get_version = getattr(frappe.translate, "get_translation_version", None)
	# //// Neoffice — the build version alone does not change when a translation does: see the function.
	return get_version() if get_version else texts_version(get_user_lang())


def get_meta(app_path, title, favicon):
	meta = frappe._dict()
	if app_path:
		meta = get_meta_from_document(app_path)

	route_meta = frappe.get_all("Website Meta Tag", {"parent": app_path}, ["key", "value"])
	description = frappe.db.get_single_value("LMS Settings", "meta_description")
	image = frappe.db.get_single_value("LMS Settings", "meta_image")
	keywords = frappe.db.get_single_value("LMS Settings", "meta_keywords")

	if len(route_meta) > 0:
		for row in route_meta:
			if row.key == "title":
				meta["title"] = row.value
			elif row.key == "image":
				meta["image"] = row.value
			elif row.key == "description":
				meta["description"] = f"{meta.get('description', '')} {row.value}"
			elif row.key == "keywords":
				meta["keywords"] = f"{meta.get('keywords', '')} {row.value}"
			elif row.key == "link":
				meta["link"] = row.value

	if not meta.get("title"):
		meta["title"] = title

	if not meta.get("description"):
		meta["description"] = description

	if not meta.get("image"):
		meta["image"] = image or favicon

	meta["keywords"] = f"{meta.get('keywords')}, {keywords}"

	if not meta:
		meta = {
			"title": title,
			"image": favicon,
			"description": description,
		}

	return meta


def can_access_batch(batch):
	"""Published, or the caller authors or is enrolled in it."""
	if frappe.db.get_value("LMS Batch", batch, "published"):
		return True
	if can_author_batch(batch):
		return True
	return bool(frappe.db.exists("LMS Batch Enrollment", {"batch": batch, "member": frappe.session.user}))


def get_meta_from_document(app_path):
	if app_path == "courses":
		return {
			"title": _("Course List"),
			"keywords": "All Courses, Courses, Learn",
			"link": get_lms_route("courses"),
		}

	if re.match(r"^courses/.*$", app_path):
		if "new/edit" in app_path:
			return {
				"title": _("New Course"),
				"image": frappe.db.get_single_value("Website Settings", "banner_image"),
				"keywords": "New Course, Create Course",
				"link": get_lms_route("courses/new/edit"),
			}
		course_name = app_path.split("/")[1]
		if not can_access_course(course_name):
			return frappe._dict()
		course = frappe.db.get_value(
			"LMS Course",
			course_name,
			["title", "image", "description", "tags"],
			as_dict=True,
		)

		if not course:
			return frappe._dict()

		if course.description:
			soup = BeautifulSoup(course.description, "html.parser")
			course.description = escape_html(soup.get_text())

		return {
			"title": course.title,
			"image": course.image,
			"description": course.description,
			"keywords": course.tags,
			"link": get_lms_route(f"courses/{course_name}"),
		}

	if app_path == "batches":
		return {
			"title": _("Batches"),
			"keywords": "All Batches, Batches, Learn",
			"link": get_lms_route("batches"),
		}
	if re.match(r"^batches/details/.*$", app_path):
		batch_name = app_path.split("/")[2]
		if not can_access_batch(batch_name):
			return frappe._dict()
		batch = frappe.db.get_value(
			"LMS Batch",
			batch_name,
			["title", "meta_image", "batch_details", "category", "medium"],
			as_dict=True,
		)

		if not batch:
			return frappe._dict()

		if batch.batch_details:
			soup = BeautifulSoup(batch.batch_details, "html.parser")
			batch.batch_details = escape_html(soup.get_text())

		return {
			"title": batch.title,
			"image": batch.meta_image,
			"description": batch.batch_details,
			"keywords": f"{batch.category} {batch.medium}",
			"link": get_lms_route(f"batches/details/{batch_name}"),
		}

	if re.match(r"^batches/.*$", app_path):
		batch_name = app_path.split("/")[1]
		if "new/edit" in app_path:
			return {
				"title": _("New Batch"),
				"keywords": "New Batch, Create Batch",
				"link": get_lms_route("batches/new/edit"),
			}
		if not can_access_batch(batch_name):
			return frappe._dict()
		batch = frappe.db.get_value(
			"LMS Batch",
			batch_name,
			["title", "meta_image", "batch_details", "category", "medium"],
			as_dict=True,
		)

		if not batch:
			return frappe._dict()

		if batch.batch_details:
			soup = BeautifulSoup(batch.batch_details, "html.parser")
			batch.batch_details = escape_html(soup.get_text())

		return {
			"title": batch.title,
			"image": batch.meta_image,
			"description": batch.batch_details,
			"keywords": f"{batch.category} {batch.medium}",
			"link": get_lms_route(f"batches/{batch_name}"),
		}

	if app_path == "job-openings":
		return {
			"title": _("Job Openings"),
			"keywords": "Job Openings, Jobs, Vacancies",
			"link": get_lms_route("job-openings"),
		}

	if re.match(r"^job-openings/.*$", app_path):
		job_opening_name = app_path.split("/")[1]
		job_opening = frappe.db.get_value(
			"Job Opportunity",
			job_opening_name,
			["job_title", "company_logo", "description", "status", "owner"],
			as_dict=True,
		)

		if not job_opening or not can_see_job(job_opening.status, job_opening.owner):
			return frappe._dict()

		if job_opening.description:
			soup = BeautifulSoup(job_opening.description, "html.parser")
			job_opening.description = escape_html(soup.get_text())

		return {
			"title": job_opening.job_title,
			"image": job_opening.company_logo,
			"description": job_opening.description,
			"keywords": "Job Openings, Jobs, Vacancies",
			"link": get_lms_route(f"job-openings/{job_opening_name}"),
		}

	if app_path == "statistics":
		return {
			"title": _("Statistics"),
			"keywords": "Enrollment Count, Completion, Signups",
			"link": get_lms_route("statistics"),
		}

	if re.match(r"^user/.*$", app_path):
		username = app_path.split("/")[1]
		user = frappe.db.get_value(
			"User",
			{
				"username": username,
			},
			["full_name", "user_image", "bio"],
			as_dict=True,
		)

		if not user:
			return frappe._dict()

		if user.bio:
			soup = BeautifulSoup(user.bio, "html.parser")
			user.bio = escape_html(soup.get_text())

		return {
			"title": user.full_name,
			"image": user.user_image,
			"description": user.bio,
			"keywords": f"{user.full_name}, {user.bio}",
			"link": get_lms_route(f"user/{username}"),
		}

	if re.match(r"^badges/.*/.*$", app_path):
		badgeName = app_path.split("/")[1]
		email = app_path.split("/")[2]
		badge = frappe.db.get_value(
			"LMS Badge",
			badgeName,
			["title", "image", "description"],
			as_dict=True,
		)

		if not badge:
			return frappe._dict()
		return {
			"title": badge.title,
			"image": badge.image,
			"description": badge.description,
			"keywords": f"{badge.title}, {badge.description}",
			"link": get_lms_route(f"badges/{badgeName}/{email}"),
		}

	if app_path == "quizzes":
		return {
			"title": _("Quizzes"),
			"keywords": "Quizzes, interactive quizzes, online quizzes",
			"link": get_lms_route("quizzes"),
		}

	if re.match(r"^quizzes/[^/]+$", app_path):
		quiz_name = app_path.split("/")[1]
		quiz = frappe.db.get_value(
			"LMS Quiz",
			quiz_name,
			["title"],
			as_dict=True,
		)

		if not quiz:
			return frappe._dict()
		if quiz:
			return {
				"title": quiz.title,
				"keywords": quiz.title,
				"link": get_lms_route(f"quizzes/{quiz_name}"),
			}

	if app_path == "assignments":
		return {
			"title": _("Assignments"),
			"keywords": "Assignments, interactive assignments, online assignments",
			"link": get_lms_route("assignments"),
		}

	if re.match(r"^assignments/edit/[^/]+$", app_path):
		assignment_name = app_path.split("/")[2]
		assignment = frappe.db.get_value(
			"LMS Assignment",
			assignment_name,
			["title"],
			as_dict=True,
		)

		if not assignment:
			return frappe._dict()
		if assignment:
			return {
				"title": assignment.title,
				"keywords": assignment.title,
				"link": get_lms_route(f"assignments/edit/{assignment_name}"),
			}

	if app_path == "programs":
		return {
			"title": _("Programs"),
			"keywords": "All Programs, Programs, Learn",
			"link": get_lms_route("programs"),
		}

	if app_path == "certified-participants":
		return {
			"title": _("Certified Participants"),
			"keywords": "All Certified Participants, Certified Participants, Learn, Certification",
			"link": get_lms_route("certified-participants"),
		}

	return {}
