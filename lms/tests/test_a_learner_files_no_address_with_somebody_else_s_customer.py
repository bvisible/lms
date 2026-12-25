# //// Neoffice — added file (no upstream equivalent): the billing form of a course wrote on an address all that the browser
# //// sent, past every permission.
"""A learner who pays a course files their billing address with their own customer, and with nobody else.

What the browser sends beside the form (the links, the « shipping address » tick, any field of an address) was written as it
came: the next delivery of somebody else's customer went where the learner said. Played here by a learner of the portal,
through the method their page calls. Beside it, what must stay: one address of theirs, corrected at each purchase.
"""

import pickle
from unittest import mock

import frappe
from frappe.model.document import get_controller
from frappe.tests.roles import as_role, make_persona

from lms.lms import payments
from lms.lms.api import validate_billing_access
from lms.lms.test_helpers import BaseTestUtils

LEARNER = "zz-learner-pays-a-course@example.com"
STRANGER = "zz-stranger-to-the-learner@example.com"
FORM = {
	"billing_name": "Zoe Learner",
	"address_line1": "Rue Typed",
	"city": "Sion",
	"country": "Switzerland",
	"pincode": "1950",
	"phone": "+41 27 555 71 09",
}


def for_the(customer):
	return {"link_doctype": "Customer", "link_name": customer}


class TestALearnerFilesNoAddressWithSomebodyElsesCustomer(BaseTestUtils):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# A site without ERPNext has no customer: there is nobody else's to write to
		cls._require(
			bool(frappe.db.exists("DocType", "Customer")), "these tests need the customers of ERPNext"
		)
		mark = frappe.generate_hash(length=6)
		instructor = cls._create_user(f"zz-ins-{mark}@example.com", "Ina", "Instructor", ["Course Creator"])
		cls.course = cls._create_course(title=f"ZZ Paid Course {mark}", instructor=instructor.name)
		cls.course.db_set({"paid_course": 1, "course_price": 100, "currency": "CHF"}, update_modified=False)
		cls.source = frappe.get_doc({"doctype": "LMS Source", "source": f"ZZ Source {mark}"}).insert().name

	def setUp(self):
		super().setUp()
		gateway = mock.Mock(**{"get_payment_url.return_value": "https://example.test/pay"})
		controller = mock.patch.object(payments, "get_controller", return_value=gateway)
		controller.start()
		self.addCleanup(controller.stop)
		self.company = self.a_customer("Company")
		self.depot = self.the_office_files(self.company)
		self.own = self.a_customer("Own")
		make_persona("portal_customer", email=LEARNER, customer=self.own)

	# ----------------------------------------------------------------- the scenery

	def a_customer(self, which):
		name = f"ZZ Course {which} {frappe.generate_hash(length=6)}"
		customer = frappe.get_doc({"doctype": "Customer", "customer_name": name, "customer_type": "Company"})
		return customer.insert(ignore_permissions=True, ignore_mandatory=True).name

	def an_address(self, *customers, **values):
		return {
			"doctype": "Address",
			"address_title": f"ZZ {frappe.generate_hash(length=6)}",
			"address_type": "Shipping",
			"address_line1": "Rue du Depot",
			"city": "Lausanne",
			"country": "Switzerland",
			"is_shipping_address": 1,
			"links": [for_the(customer) for customer in customers],
			**values,
		}

	def a_supplier(self):
		supplier = {"doctype": "Supplier", "supplier_name": f"ZZ Course {frappe.generate_hash(length=6)}"}
		return frappe.get_doc(supplier).insert(ignore_permissions=True, ignore_mandatory=True).name

	def what_they_were(self):
		"""A lead, the opportunity it gave and a prospect, by the field of the customer that keeps each."""
		mark = frappe.generate_hash(length=6)
		company = frappe.db.get_value("Company", {}, "name")

		def made(**values):
			return frappe.get_doc(values).insert(ignore_permissions=True, ignore_mandatory=True).name

		lead = made(doctype="Lead", lead_name=f"ZZ {mark}")
		opportunity = made(
			doctype="Opportunity", opportunity_from="Lead", party_name=lead, company=company, currency="CHF"
		)
		prospect = made(doctype="Prospect", company_name=f"ZZ {mark}", company=company)
		return {
			"lead_name": ("Lead", lead),
			"opportunity_name": ("Opportunity", opportunity),
			"prospect_name": ("Prospect", prospect),
		}

	def the_contact_names(self, account, *parties):
		"""And these parties only: the account is no portal user of a customer any more."""
		contact = frappe.db.get_value(
			"Contact Email", {"email_id": account, "parenttype": "Contact"}, "parent"
		)
		contact = frappe.get_doc("Contact", contact)
		contact.set("links", [{"link_doctype": party, "link_name": name} for party, name in parties])
		contact.save(ignore_permissions=True)
		frappe.db.delete("Portal User", {"user": account})

	def the_office_files(self, *customers, **values):
		with as_role("sales_user"):
			return frappe.get_doc(self.an_address(*customers, **values)).insert().name

	def the_learner_pays(self, **sent):
		"""What the page sends, and what somebody adds to it; the address the payment names."""
		with as_role(LEARNER):
			payments.get_payment_link(
				doctype="LMS Course",
				docname=self.course.name,
				address={**FORM, "source": self.source, "member_consent": 1, **sent},
				payment_for_certificate=0,
			)
		return frappe.get_last_doc("LMS Payment", filters={"member": LEARNER}).address

	def stored(self, address):
		"""The address as it is written, its links included, but for who touched it last and when."""
		written = frappe.get_doc("Address", address).as_dict(no_default_fields=True)
		written["links"] = self.links_of(address)
		return {**written, "owner": frappe.db.get_value("Address", address, "owner")}

	def links_of(self, address):
		rows = frappe.get_all(
			"Dynamic Link",
			filters={"parenttype": "Address", "parent": address},
			fields=["link_doctype", "link_name"],
		)
		return sorted((row.link_doctype, row.link_name) for row in rows)

	def the_next_delivery_of(self, customer):
		from erpnext.accounts.party import get_party_shipping_address

		return get_party_shipping_address("Customer", customer)

	# ------------------------------------------------------------------ what is refused

	def test_the_links_sent_are_not_written(self):
		theirs, mine = for_the(self.company), for_the(self.own)
		for way, links in {"theirs alone": [theirs], "theirs beside mine": [mine, theirs]}.items():
			for purchase in ("the first", "the next"):
				with self.subTest(way=way, purchase=purchase):
					written = self.the_learner_pays(links=links, is_shipping_address=1)
					self.assertEqual(self.links_of(written), [("Customer", self.own)])
					self.assertEqual(self.the_next_delivery_of(self.company), self.depot)

	def test_nor_is_another_address_written_under_its_name(self):
		"""Frappe refuses it to who does not know when the other one was made and last changed."""
		self.the_learner_pays()
		before = self.stored(self.depot)
		of_the_depot = frappe.db.get_value(
			"Address", self.depot, ["name", "owner", "creation", "modified"], as_dict=True
		)
		sent = {field: str(value) for field, value in of_the_depot.items()}
		self.assertNotEqual(self.the_learner_pays(**sent), self.depot)
		self.assertEqual(self.stored(self.depot), before)

	def test_nor_anything_that_is_not_on_the_form(self):
		as_it_is = self.stored(self.the_learner_pays())
		beside_the_form = {"is_shipping_address": 1, "disabled": 1, "fax": "+41 27 555 71 10"}
		for field, value in beside_the_form.items():
			with self.subTest(field=field):
				self.assertEqual(self.stored(self.the_learner_pays(**{field: value})), as_it_is)

	def test_an_address_that_names_somebody_else_too_is_left_to_them(self):
		"""The office wrote the learner's e-mail on it: it was found by that e-mail, and rewritten for both customers."""
		shared = self.the_office_files(self.own, self.company, email_id=LEARNER)
		before = self.stored(shared)
		written = self.the_learner_pays()
		self.assertNotEqual(written, shared)
		self.assertEqual(self.stored(shared), before)
		self.assertEqual(self.links_of(written), [("Customer", self.own)])

	def test_nor_is_an_address_that_somebody_else_made_with_their_e_mail(self):
		"""Its maker reads it: the learner's own address was written on it."""
		make_persona("portal_customer", email=STRANGER)
		with as_role(STRANGER):
			planted = frappe.get_doc(self.an_address(email_id=LEARNER, address_type="Billing")).insert().name
		self.assertEqual(self.links_of(planted), [])
		self.assertNotEqual(self.the_learner_pays(), planted)
		self.assertEqual(frappe.db.get_value("Address", planted, "address_line1"), "Rue du Depot")

	def test_it_is_not_filed_with_the_supplier_the_learner_works_for(self):
		"""Our orders go where the address of the supplier says. Frappe copied there every link of the learner's contact."""
		self.the_contact_names(LEARNER, ("Supplier", self.a_supplier()))
		for purchase in ("the first", "the next"):
			with self.subTest(purchase=purchase):
				self.assertEqual(self.links_of(self.the_learner_pays()), [])

	def test_nor_with_the_company_that_wrote_their_e_mail_beside_its_own(self):
		"""They buy for themselves: the company would be billed at their home from then on."""
		contact = {"doctype": "Contact", "first_name": "ZZ Company", "links": [for_the(self.company)]}
		contact["email_ids"] = [
			{"email_id": "zz-company-of-the-learner@example.com", "is_primary": 1},
			{"email_id": LEARNER},
		]
		frappe.get_doc(contact).insert(ignore_permissions=True)
		self.assertEqual(self.links_of(self.the_learner_pays()), [("Customer", self.own)])

	def test_nor_with_the_customer_that_took_them_off(self):
		"""The contact goes on naming it, for the office; the theme writes who was taken off."""
		if "neoffice_theme" not in frappe.get_installed_apps():
			self.skipTest("nobody is taken off without neoffice_theme")
		supplier = self.a_supplier()
		self.the_contact_names(LEARNER, ("Customer", self.own), ("Supplier", supplier))
		frappe.db.set_value("Customer", self.own, "neo_portal_taken_back", LEARNER)
		first = self.the_learner_pays()
		self.assertNotIn(("Customer", self.own), self.links_of(first))
		self.assertEqual(self.the_learner_pays(), first)

	def test_the_address_of_the_supplier_is_left_to_the_office(self):
		"""Its contact pays a course: our orders would go to their home."""
		supplier = self.a_supplier()
		self.the_contact_names(LEARNER, ("Supplier", supplier))
		known = self.an_address(email_id=LEARNER, is_shipping_address=0)
		known["links"] = [{"link_doctype": "Supplier", "link_name": supplier}]
		known = frappe.get_doc(known).insert(ignore_permissions=True).name
		self.assertNotEqual(self.the_learner_pays(), known)
		self.assertEqual(frappe.db.get_value("Address", known, "address_line1"), "Rue du Depot")

	# ----------------------------------------------------------------------- what stays

	def test_one_address_is_theirs_and_each_purchase_corrects_it(self):
		first = self.the_learner_pays()
		again = self.the_learner_pays(address_line1="Rue Corrected", address_line2="c/o Zoe", state="Valais")
		self.assertEqual(again, first)
		address = frappe.get_doc("Address", first)
		self.assertEqual(address.owner, LEARNER)
		self.assertEqual(self.links_of(first), [("Customer", self.own)])
		self.assertEqual(
			(address.address_line1, address.address_line2, address.state, address.city, address.pincode),
			("Rue Corrected", "c/o Zoe", "Valais", "Sion", "1950"),
		)
		self.assertEqual((address.address_type, address.phone), ("Billing", "+41 27 555 71 09"))

	def test_the_one_the_office_made_for_their_customer_alone_is_corrected_too(self):
		made = self.the_office_files(self.own, email_id=LEARNER)
		self.assertEqual(self.the_learner_pays(), made)
		self.assertEqual(frappe.db.get_value("Address", made, "address_line1"), "Rue Typed")

	def test_the_one_of_the_lead_they_were_is_corrected_too(self):
		"""ERPNext leaves on the address of a customer the lead, the opportunity and the prospect it was."""
		were = self.what_they_were()
		frappe.db.set_value("Customer", self.own, {field: name for field, (_, name) in were.items()})
		known = self.an_address(self.own, email_id=LEARNER, is_shipping_address=0)
		known["links"] += [{"link_doctype": party, "link_name": name} for party, name in were.values()]
		known = frappe.get_doc(known).insert(ignore_permissions=True).name
		self.assertEqual(self.the_learner_pays(), known)

	def test_the_one_they_made_for_the_supplier_they_work_for_is_not_multiplied(self):
		"""Written before a new one named customers only."""
		supplier = self.a_supplier()
		self.the_contact_names(LEARNER, ("Supplier", supplier))
		known = self.an_address(email_id=LEARNER, is_shipping_address=0)
		known["links"] = [{"link_doctype": "Supplier", "link_name": supplier}]
		known = frappe.get_doc(known).insert(ignore_permissions=True).name
		frappe.db.set_value("Address", known, "owner", LEARNER)
		self.assertEqual(self.the_learner_pays(), known)

	def test_a_webhook_may_send_it(self):
		"""It puts the whole address in the queue: a learner paid and read an error."""
		sent = []

		def queue(address, *args):
			sent.append(pickle.dumps(address))

		with mock.patch.object(get_controller("Address"), "on_change", queue, create=True):
			self.the_learner_pays()
			self.the_learner_pays()
		self.assertEqual(len(sent), 2)

	def test_a_learner_of_no_customer_has_an_address_that_names_nobody(self):
		for contact in frappe.get_all("Contact Email", {"email_id": LEARNER}, pluck="parent"):
			frappe.delete_doc("Contact", contact, force=True, ignore_permissions=True)
		first = self.the_learner_pays()
		self.assertEqual(self.links_of(first), [])
		self.assertEqual(self.the_learner_pays(), first)

	def test_the_form_shows_the_address_it_corrects(self):
		self.the_office_files(self.own, self.company, email_id=LEARNER)

		def shown():
			with as_role(LEARNER):
				return validate_billing_access("course", self.course.name)["address"]

		self.assertFalse(shown())
		written = self.the_learner_pays()
		self.the_office_files(self.own, self.company, email_id=LEARNER)
		self.assertEqual((shown().name, shown().address_line1), (written, "Rue Typed"))
