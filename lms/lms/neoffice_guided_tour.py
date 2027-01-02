# //// Neoffice — added file (no upstream equivalent).
"""The guided tours of a lesson, `{{ GuidedTour("make-a-quotation") }}`: the film of the software cut in steps and chapters,
watched or done by the learner.

They exist on ONE school, the one that teaches the software itself: the app that holds their player declares it
(`neoffice_lms_tour_player = ["/tour"]`, the page that plays a tour by its name) and is installed there only. On every other
school nothing declares it: the settings sent to the page are upstream's, the macro shows nothing, and a lesson that holds one
is a lesson without a film.

The browser plays a tour and knows when it was watched to its end (frontend/src/utils/guidedTour.ts); the server only has to
know that the lesson holds a film, for its icon and so that a passed quiz does not finish it before the film."""

import frappe

from lms.lms.md import find_macros


def tour_player() -> str:
	"""The page that plays the tours, or nothing."""
	declared = frappe.get_hooks("neoffice_lms_tour_player") or []
	return declared[-1] if declared else ""


def has_guided_tour(text: str | None) -> bool:
	if not isinstance(text, str) or "GuidedTour" not in text:
		return False
	return bool(tour_player()) and any(name == "GuidedTour" for name, _value in find_macros(text))


def is_guided_tour_block(block: dict) -> bool:
	"""Once a lesson went through the editor, the macro is kept as it is written in a `lessonSource` block."""
	return block.get("type") == "lessonSource" and has_guided_tour((block.get("data") or {}).get("source"))
