import frappe
from frappe import _

from lms.lms import telemetry
from lms.lms.user_emails import get_email_address
from lms.lms.utils import (
	complete_enrollment,
	get_lms_route,
	get_order_summary,
)

GATEWAY_NOT_CONFIGURED_TITLE = "Payment Gateway Not Configured"


def get_payment_gateway():
	return frappe.db.get_single_value("LMS Settings", "payment_gateway")


def get_controller(payment_gateway):
	validate_payment_gateway(payment_gateway)

	from payments.utils import get_payment_gateway_controller

	return get_payment_gateway_controller(payment_gateway)


def validate_payment_gateway(payment_gateway):
	"""Fail with an actionable message instead of a permission error from the payments app."""
	if "payments" not in frappe.get_installed_apps():
		frappe.throw(
			_("The Payments app is not installed. Please contact the administrator."),
			title=_(GATEWAY_NOT_CONFIGURED_TITLE),
		)

	if not payment_gateway:
		frappe.throw(
			_("No payment gateway is configured. Please contact the administrator."),
			title=_(GATEWAY_NOT_CONFIGURED_TITLE),
		)

	if not frappe.db.exists("Payment Gateway", payment_gateway):
		frappe.throw(
			_("The configured payment gateway {0} does not exist. Please contact the administrator.").format(
				frappe.bold(payment_gateway)
			),
			title=_(GATEWAY_NOT_CONFIGURED_TITLE),
		)


@frappe.whitelist(methods=["POST"])
def get_payment_link(
	doctype: str,
	docname: str,
	address: dict,
	payment_for_certificate: int,
	coupon_code: str | None = None,
):
	payment_gateway = get_payment_gateway()
	address = frappe._dict(address)
	# The price and its GST follow the billing country, so it has to be the one
	# on this checkout rather than whatever an older address or the profile says.
	if not address.get("country") or not isinstance(address.country, str):
		frappe.throw(_("Please select the country of your billing address."))
	redirect_to = get_redirect_url(doctype, docname, payment_for_certificate)

	details = frappe._dict(get_order_summary(doctype, docname, coupon=coupon_code, country=address.country))
	title = details.title
	currency = details.currency
	original_amount = details.original_amount
	discount_amount = details.get("discount_amount", 0)
	gst_amount = details.get("gst_applied", 0)
	amount = original_amount - discount_amount
	amount_with_gst = get_amount_with_gst(amount, gst_amount)
	coupon = details.get("coupon")
	total_amount = amount_with_gst if amount_with_gst else amount

	# Checkout is reachable from a stale tab or the back button. Paying again for
	# access the learner already has would charge them twice, count another
	# coupon redemption, and grant nothing. The billing details they typed are
	# still worth keeping.
	if already_has_access(doctype, docname, payment_for_certificate):
		save_address(address)
		return redirect_to

	# Resolve the controller before writing anything: get_controller validates the
	# gateway and fails with an actionable message, so a misconfigured gateway
	# doesn't leave an orphan Address / LMS Payment row behind.
	controller = get_controller(payment_gateway) if total_amount > 0 else None

	payment = record_payment(
		address,
		doctype,
		docname,
		amount,
		original_amount,
		currency,
		amount_with_gst,
		discount_amount,
		payment_for_certificate,
		coupon_code,
		coupon,
	)

	if total_amount <= 0:
		frappe.db.set_value("LMS Payment", payment.name, "payment_received", 1)
		telemetry.payment_received(payment.name)
		complete_enrollment(payment.name, doctype, docname)
		return redirect_to

	payment_details = {
		"amount": total_amount,
		"title": f"Payment for {doctype} {title} {docname}",
		"description": f"{address.billing_name}'s payment for {title}",
		"reference_doctype": doctype,
		"reference_docname": docname,
		"payer_email": get_email_address(),
		"payer_name": address.billing_name,
		"currency": currency,
		"payment_gateway": payment_gateway,
		"redirect_to": redirect_to,
		"payment": payment.name,
		"receipt": payment.name,
	}

	# The controller creates the order itself when no `order_id` is supplied
	# (see RazorpaySettings.get_payment_url). Pre-creating one here made the
	# gateway skip that branch and left two Integration Requests per attempt
	# (one in paise without an `order_id`, one in rupees with it), which
	# update_payment_record's "creation desc, limit 1" lookup can resolve to the
	# wrong row.
	return controller.get_payment_url(**payment_details)


def already_has_access(doctype: str, docname: str, payment_for_certificate: int) -> bool:
	member = frappe.session.user

	if int(payment_for_certificate):
		return bool(
			frappe.db.get_value(
				"LMS Enrollment", {"member": member, "course": docname}, "purchased_certificate"
			)
		)

	if doctype == "LMS Course":
		return bool(frappe.db.exists("LMS Enrollment", {"member": member, "course": docname}))

	return bool(frappe.db.exists("LMS Batch Enrollment", {"member": member, "batch": docname}))


def get_amount_with_gst(amount: float, gst_amount: float) -> float:
	amount_with_gst = 0
	if gst_amount:
		amount_with_gst = amount + gst_amount

	return amount_with_gst


def record_payment(
	address: dict,
	doctype: str,
	docname: str,
	amount: float,
	original_amount: float,
	currency: str,
	amount_with_gst: float = 0,
	discount_amount: float = 0,
	payment_for_certificate: int = 0,
	coupon_code: str | None = None,
	coupon: str | None = None,
):
	address = frappe._dict(address)
	address_name = save_address(address)

	payment_doc = frappe.new_doc("LMS Payment")
	payment_doc.update(
		{
			"member": frappe.session.user,
			"billing_name": address.billing_name,
			"address": address_name,
			"amount": amount,
			"currency": currency,
			"discount_amount": discount_amount,
			"amount_with_gst": amount_with_gst,
			"gstin": address.gstin,
			"pan": address.pan,
			"source": address.source,
			"payment_for_document_type": doctype,
			"payment_for_document": docname,
			"payment_for_certificate": payment_for_certificate,
			"member_consent": address.member_consent,
		}
	)
	if coupon_code:
		payment_doc.update(
			{
				"coupon": coupon,
				"coupon_code": coupon_code,
				"discount_amount": discount_amount,
				"original_amount": original_amount,
			}
		)

	payment_doc.save(ignore_permissions=True)
	return payment_doc


def get_redirect_url(doctype: str, docname: str, payment_for_certificate: int) -> str:
	if int(payment_for_certificate):
		return get_lms_route(f"courses/{docname}/certification")
	elif doctype == "LMS Course":
		return get_lms_route(f"courses/{docname}")
	else:
		return get_lms_route(f"batches/{docname}")


# //// Neoffice — the fields of the billing form (Billing.vue) that an address has; India's localisation adds gstin.
BILLING_ADDRESS_FIELDS = (
	"address_line1",
	"address_line2",
	"city",
	"state",
	"pincode",
	"country",
	"phone",
	"gstin",
)


# //// Neoffice — rewritten. Upstream writes on the address all that the browser sends, past every permission: with « links »
# //// and « is_shipping_address » a learner made theirs the delivery address of somebody else's customer. Only the form is
# //// written now, on an address of theirs, and a new one goes to their own customers. To be dropped the day upstream takes
# //// the form's fields only.
def save_address(address: dict) -> str:
	user = frappe.session.user
	own_address = get_own_billing_address(user)
	address_doc = frappe.get_doc("Address", own_address) if own_address else frappe.new_doc("Address")
	if not address_doc.links:
		for customer in get_customers_of_own_contact(user):
			address_doc.append("links", {"link_doctype": "Customer", "link_name": customer})
		# Frappe would give one that names nobody every link of its owner's contact: a supplier, our own company
		address_doc.link_address = leave_it_to_nobody

	address_doc.update({field: address.get(field) for field in BILLING_ADDRESS_FIELDS if field in address})
	address_doc.update(
		{
			"address_title": frappe.db.get_value("User", frappe.session.user, "full_name"),
			"address_type": "Billing",
			"is_primary_address": 1,
			"email_id": get_email_address(),
		}
	)
	address_doc.save(ignore_permissions=True)
	return address_doc.name


# //// Neoffice — added. In place of Address.link_address, and a function of the module: a webhook on Address puts the whole
# //// document in the queue, where nothing local to a call can go.
def leave_it_to_nobody() -> bool:
	return False


# //// Neoffice — added. Upstream takes the last address that carries the learner's e-mail: the office may have written it on
# //// one that is of another customer too, and any account may write it on an address of its own, which it then reads.
def get_own_billing_address(user: str) -> str | None:
	"""The last address with this account's e-mail that is theirs alone: of their customers, or made by them and of nobody
	but what their contact names besides, as the supplier they work for."""
	# //// Neoffice — the account's e-mail through upstream's get_email_address: a login is not always an e-mail
	addresses = frappe.get_all(
		"Address", filters={"email_id": get_email_address(user)}, fields=["name", "owner"], order_by="creation desc"
	)
	own_parties = get_own_parties(user) if addresses else set()
	besides = (
		{link for link in get_links_of_own_contact(user) if link[0] != "Customer"} if addresses else set()
	)
	for address in addresses:
		links = frappe.get_all(
			"Dynamic Link",
			filters={"parenttype": "Address", "parent": address.name},
			fields=["link_doctype", "link_name"],
		)
		named = {(link.link_doctype, link.link_name) for link in links}
		if (named and named <= own_parties) or (address.owner == user and named <= own_parties | besides):
			return address.name
	return None


# //// Neoffice — added, see get_own_billing_address.
def get_own_parties(user: str) -> set:
	"""Their customers, and the lead, the opportunity or the prospect each one was: ERPNext leaves it on the address."""
	customers = get_own_customers(user)
	parties = {("Customer", customer) for customer in customers}
	was = {"Lead": "lead_name", "Opportunity": "opportunity_name", "Prospect": "prospect_name"}
	if customers:
		filters = {"name": ["in", list(customers)]}
		for customer in frappe.get_all("Customer", filters=filters, fields=list(was.values())):
			parties |= {(doctype, customer[field]) for doctype, field in was.items() if customer[field]}
	return parties


# //// Neoffice — added. The theme knows all the customers of an account, and who was taken off one of them.
def get_own_customers(user: str) -> set:
	if "neoffice_theme" in frappe.get_installed_apps():
		from neoffice_theme.booking.recognition import customers_of_account

		return set(customers_of_account(user))
	return {name for doctype, name in get_links_of_own_contact(user) if doctype == "Customer"}


# //// Neoffice — added. Where a new address goes: Frappe's own choice (Address.link_address), the contact whose e-mail is
# //// theirs. A company may have written that e-mail beside another one on its own contact, and is not billed at their home.
def get_customers_of_own_contact(user: str) -> list:
	own_customers = get_own_customers(user)
	links = get_links_of_own_contact(user)
	return [name for doctype, name in links if doctype == "Customer" and name in own_customers]


# //// Neoffice — added, see above.
def get_links_of_own_contact(user: str) -> list:
	contact = frappe.db.get_value("Contact", {"email_id": get_email_address(user)})
	if not contact:
		return []
	links = frappe.get_all(
		"Dynamic Link",
		filters={"parenttype": "Contact", "parent": contact},
		fields=["link_doctype", "link_name"],
		order_by="idx",
	)
	return [(link.link_doctype, link.link_name) for link in links]
