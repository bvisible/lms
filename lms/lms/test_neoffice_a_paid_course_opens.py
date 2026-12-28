# //// Neoffice — added file (no upstream equivalent)
# //// A paid course opens for the person who bought it, whoever books the payment, account or not. Two holes, found on 2026-12-28:
# //// an enrolment made for somebody else is refused since upstream's v15.0.0, so an accountant could not record the payment of a
# //// course; and a visitor of the shop who has no account paid and was enrolled nowhere, with a line in the Error Log for all news.

from unittest.mock import patch

import frappe
from frappe.tests.roles import as_role
from frappe.tests.utils import FrappeTestCase
from frappe.translate import print_language
from frappe.utils import add_months, getdate, nowdate

from lms.lms import neoffice_commerce as commerce

VISITOR = "essais+ci-course-visitor@neoemail.ch"
BUYER = "essais+ci-course-buyer@neoemail.ch"


def lay(doctype, **values):
	"""A row as the code reads it, without the acts that make it: the shop and its payment have their own tests."""
	doc = frappe.new_doc(doctype)
	doc.update(values)
	doc.name = values.get("name") or f"_Test Paid Course {frappe.generate_hash(length=8)}"
	doc.db_insert()
	return doc


def make_course(title):
	item = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": title,
			"item_name": title,
			"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
			"stock_uom": "Nos",
			"is_stock_item": 0,
		}
	).insert(ignore_permissions=True)
	return frappe.get_doc(
		{
			"doctype": "LMS Course",
			"title": title,
			"short_introduction": "A filmed programme",
			"description": "<p>A filmed programme</p>",
			"instructors": [{"instructor": "Administrator"}],
			"published": 1,
			"paid_course": 1,
			"course_price": 95,
			"currency": frappe.db.get_value("Currency", {"enabled": 1}, "name"),
			"neo_item": item.name,
			"neo_offers": [{"label": "1 year", "months": 12, "price": 95}],
		}
	).insert(ignore_permissions=True)


class TestAPaidCourseOpens(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.course, cls.other = (make_course(f"_Test Paid Course {name}") for name in ("Yoga", "Joinery"))
		cls.contact = lay("Contact", first_name="Ada", last_name="Lovelace", email_id=VISITOR)
		frappe.get_doc(
			{"doctype": "User", "email": BUYER, "first_name": "Grace", "send_welcome_email": 0}
		).insert(ignore_permissions=True)

	def setUp(self):
		# Frappe 15 takes back what a class wrote, not what each test did.
		self.addCleanup(frappe.clear_document_cache, "System Settings", "System Settings")
		frappe.db.savepoint("a_paid_course")
		self.addCleanup(frappe.db.rollback, save_point="a_paid_course")
		self.enterContext(print_language("en"))
		self.letters = self.enterContext(patch.object(frappe, "sendmail"))
		self.enterContext(patch.object(frappe, "enqueue", self.queue(frappe.enqueue)))
		frappe.db.set_single_value("System Settings", "login_with_email_link", 1)

	def queue(self, enqueue):
		"""The letter is written at once here. A site writes it once the payment is saved: sending one saves what is under way."""

		def run(method, **options):
			if getattr(method, "__name__", "") != "tell_the_buyer":
				return enqueue(method, **options)
			self.assertTrue(options.pop("enqueue_after_commit"))
			options.pop("queue")
			return method(**options)

		return run

	def read_the_letter(self) -> str:
		self.letters.assert_called_once()
		letter = self.letters.call_args.kwargs
		return frappe.get_template(f"templates/emails/{letter['template']}.html").render(letter["args"])

	def invoice(self, email, *courses, order_type="Shopping Cart"):
		"""A paid invoice of the shop, or of the office with another type of order."""
		order = lay("Sales Order", order_type=order_type)
		invoice = lay("Sales Invoice", contact_email=email, contact_person=self.contact.name, outstanding_amount=0)
		for course in courses or (self.course,):
			lay(
				"Sales Invoice Item",
				parent=invoice.name,
				parenttype="Sales Invoice",
				parentfield="items",
				item_code=course.neo_item,
				sales_order=order.name,
				lms_offer="1 year",
				lms_months=12,
			)
		return invoice

	def book_the_payment_of(self, invoice):
		payment = frappe.new_doc("Payment Entry")
		payment.append("references", {"reference_doctype": "Sales Invoice", "reference_name": invoice.name})
		with as_role("accountant"):
			commerce.on_payment_entry_submitted(payment)

	def access_of(self, member):
		return dict(
			frappe.get_all(
				"LMS Enrollment", {"member": member}, ["course", "access_valid_till"], as_list=True
			)
		)

	def test_the_accountant_who_books_the_payment_opens_the_course_of_the_buyer(self):
		self.book_the_payment_of(self.invoice(BUYER))
		self.assertEqual(self.access_of(BUYER), {self.course.name: getdate(add_months(nowdate(), 12))})

	def test_a_visitor_finds_the_course_in_an_account_opened_with_what_the_checkout_knows(self):
		self.book_the_payment_of(self.invoice(VISITOR))
		self.assertEqual(self.access_of(VISITOR), {self.course.name: getdate(add_months(nowdate(), 12))})
		user = frappe.get_doc("User", VISITOR)
		self.assertEqual(
			(user.enabled, user.user_type, user.first_name, user.last_name),
			(1, "Website User", "Ada", "Lovelace"),
		)
		self.assertIn("LMS Student", frappe.get_roles(VISITOR))

	def test_the_letter_leads_to_each_course_and_says_how_a_new_account_is_entered(self):
		self.book_the_payment_of(self.invoice(VISITOR, self.course, self.other))
		html = self.read_the_letter()
		self.assertEqual(self.letters.call_args.kwargs["recipients"], [VISITOR])
		for course in (self.course, self.other):
			self.assertIn(course.title, html)
			self.assertIn(f"/login?redirect-to=/lms/courses/{course.name}#login-with-email-link", html)
		self.assertIn("No password is needed", html)

	def test_where_only_a_password_opens_the_letter_offers_to_choose_one(self):
		frappe.db.set_single_value("System Settings", "login_with_email_link", 0)
		self.book_the_payment_of(self.invoice(VISITOR))
		html = self.read_the_letter()
		self.assertIn("/update-password?key=", html)
		self.assertNotIn("No password is needed", html)

	def test_who_has_an_account_is_not_told_that_one_was_opened(self):
		self.book_the_payment_of(self.invoice(BUYER))
		html = self.read_the_letter()
		self.assertIn(f'/login?redirect-to=/lms/courses/{self.course.name}"', html)
		self.assertNotIn("We have opened an account", html)

	def test_the_same_invoice_told_twice_opens_and_writes_once(self):
		"""Its submission and its payment both reach the grant."""
		invoice = self.invoice(VISITOR)
		with as_role("accountant"):
			commerce.on_invoice_paid(invoice)
		self.book_the_payment_of(invoice)
		self.assertEqual(self.access_of(VISITOR), {self.course.name: getdate(add_months(nowdate(), 12))})
		self.letters.assert_called_once()

	def test_an_invoice_of_the_office_opens_an_account_to_nobody(self):
		"""Its contact keeps the books of a company: the address nobody typed to receive a course is not a learner's."""
		with patch.object(frappe, "log_error") as logged:
			self.book_the_payment_of(self.invoice(VISITOR, order_type="Sales"))
		self.assertFalse(frappe.db.exists("User", VISITOR))
		self.assertIn("buyer not resolvable", logged.call_args.args[0])
		self.letters.assert_not_called()

	def test_an_account_that_cannot_be_opened_does_not_refuse_the_payment(self):
		with (
			patch("lms.lms.neoffice_course_buyer._make_account", side_effect=frappe.ValidationError),
			patch.object(frappe, "log_error") as logged,
		):
			self.book_the_payment_of(self.invoice(VISITOR))
		self.assertIn("no account for the buyer", logged.call_args_list[0].args[0])
