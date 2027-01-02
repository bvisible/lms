# //// Neoffice — added file (no upstream equivalent)
# The version the browser keeps the texts of Learning under. Upstream counts on a helper of a Frappe newer than 16, and on 16 on the
# build alone, which does not change when somebody of the site changes a translation. Goes with Frappe's `get_translation_version`.

import frappe
from frappe.translate import MERGED_TRANSLATION_KEY, get_all_translations
from frappe.utils import get_build_version

try:
	from frappe.translate import process_token_field
except ImportError:  # only our Frappe marks a dictionary each time it makes it again
	process_token_field = None

# Long enough for a learner who comes back the next days, short enough for a wrong answer to go by itself.
ONE_WEEK = 7 * 24 * 60 * 60


def texts_version(lang: str) -> str:
	"""Another one after an update, and each time the dictionary of the language is made again: a Translation saved on the site is
	seen at the next page, although the browser keeps the texts for a week."""
	made = None
	if process_token_field:
		get_all_translations(lang)  # makes the dictionary, and marks it, when the cache was cleared
		made = frappe.cache.hget(MERGED_TRANSLATION_KEY, process_token_field(lang))
	return "_".join(part for part in (made, get_build_version()) if part)
