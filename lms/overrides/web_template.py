import json

import frappe
from frappe.website.doctype.web_template.web_template import WebTemplate

from lms.widgets import Widgets


class CustomWebTemplate(WebTemplate):
	"""Same as WebTemplate.render in frappe, with `widgets` added to the context."""

	def render(self, values=None):
		if not values:
			values = {}
		values = frappe.parse_json(values)
		values.update({"values": values})
		values.update({"widgets": Widgets()})
		template = self.get_template(self.standard)
		# The template is the Web Template record's own, as in frappe core.
		# //// Neoffice — neoffice-maintenance#3807: as in our frappe, a web template written in the site renders
		# //// with the restricted Jinja set (it reads, it never writes in the database); a standard one is the app's
		# //// file and keeps the default. Without it, this override undid the restriction on every site with lms.
		return frappe.render_template(  # nosemgrep
			template, values, restrict_globals=None if self.standard else True
		)
