# //// Neoffice — added file (no upstream equivalent): the public page of the courses waits for a choice.
"""The switch « Show the courses on the website » came on by itself: its default was 1, and a migrate put it on as soon as
one course was published. A house that trains its own staff, or does not use the courses at all, had asked for nothing.

Once, on a site that shows no course today, it goes off; a site whose page is open keeps it.
"""

import frappe


def execute():
	if not frappe.get_meta("LMS Settings").has_field("neo_show_on_website"):
		return
	if not frappe.db.count("LMS Course", {"published": 1}):
		frappe.db.set_single_value("LMS Settings", "neo_show_on_website", 0)
