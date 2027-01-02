# //// Neoffice — added file (no upstream equivalent)
# //// A course sold by the Commera cart takes the duration chosen on its page: the page offers the durations,
# //// a new cart line names one, and the quotation prices the line with it, marks and months included. The
# //// shop's own cart (add_offer_to_cart) is not used, nor is any app of the webshop.

import importlib
import unittest
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from lms import hooks
from lms.lms import neoffice_commerce as commerce

ITEM = "_Test Course Line Item"
COURSE = "_test-course-line"
OFFERS = [
    {"item": ITEM, "label": "3 months", "months": 3, "price": 95.0, "route": "/products/x"},
    {"item": ITEM, "label": "1 year", "months": 12, "price": 180.0, "route": "/products/x"},
    {"item": ITEM, "label": "Permanent", "months": 0, "price": 250.0, "route": "/products/x"},
]


class _Row(dict):
    """A quotation line, as the code reads it: by key and by attribute."""

    __getattr__ = dict.get

    def __setattr__(self, key, value):
        self[key] = value


class _Quotation:
    def __init__(self, *rows):
        self.items = list(rows)


class TestTheDurationsAreOfferedCheckedAndPriced(unittest.TestCase):
    def setUp(self):
        for patcher in (
            patch.object(
                commerce, "course_sold_by", side_effect=lambda code: COURSE if code == ITEM else None
            ),
            patch.object(commerce, "_the_selling_item", return_value=ITEM),
            patch.object(commerce, "offers_for", return_value=OFFERS),
            patch.object(commerce, "_currency_refusal", return_value=None),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(frappe.db, "has_column", return_value=True),
            # The refusal and the label are the code's; their translation and their display are Frappe's.
            patch.object(commerce, "_", side_effect=lambda text: text),
            patch.object(frappe, "throw", side_effect=frappe.ValidationError),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_the_page_offers_every_duration_cheapest_first_and_starts_on_the_first(self):
        choice = commerce.get_course_line_choice(["OTHER", ITEM])
        self.assertEqual(choice["key"], "lms_offer")
        self.assertEqual(
            [(o["id"], o["price"]) for o in choice["options"]],
            [("3 months", 95.0), ("1 year", 180.0), ("Permanent", 250.0)],
        )
        self.assertEqual(choice["start"], "3 months")

    def test_a_product_that_is_no_course_offers_nothing(self):
        self.assertIsNone(commerce.get_course_line_choice(["OTHER"]))

    def test_a_course_sold_one_item_per_duration_offers_no_choice(self):
        with patch.object(commerce, "_the_selling_item", return_value="ANOTHER-ITEM"):
            self.assertIsNone(commerce.get_course_line_choice([ITEM]))

    def test_a_course_with_no_published_offer_offers_nothing(self):
        with patch.object(commerce, "offers_for", return_value=[]):
            self.assertIsNone(commerce.get_course_line_choice([ITEM]))

    def test_a_market_in_another_currency_offers_nothing(self):
        with patch.object(commerce, "_currency_refusal", return_value="Courses are sold in CHF only."):
            self.assertIsNone(commerce.get_course_line_choice([ITEM]))

    def test_a_line_that_names_a_duration_is_accepted(self):
        commerce.check_course_line(ITEM, {"lms_offer": "1 year"})
        commerce.check_course_line(ITEM, '{"lms_offer": "Permanent"}')

    def test_a_line_that_names_none_is_refused(self):
        for attributes in (None, {}, {"lms_offer": ""}, '{"gift_card_amount": 50}'):
            with self.assertRaises(frappe.ValidationError, msg=repr(attributes)):
                commerce.check_course_line(ITEM, attributes)

    def test_a_line_that_names_a_duration_nobody_sells_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            commerce.check_course_line(ITEM, {"lms_offer": "10 years"})

    def test_a_line_in_another_currency_is_refused(self):
        with patch.object(commerce, "_currency_refusal", return_value="Courses are sold in CHF only."):
            with self.assertRaises(frappe.ValidationError):
                commerce.check_course_line(ITEM, {"lms_offer": "1 year"})

    def test_any_other_product_goes_into_the_cart_without_a_choice(self):
        commerce.check_course_line("OTHER", None)

    def test_the_line_costs_its_duration_and_carries_its_months(self):
        row = _Row(
            item_code=ITEM, custom_line_attributes='{"lms_offer": "1 year"}', rate=0, price_list_rate=0
        )
        commerce.price_course_lines(_Quotation(row))
        self.assertEqual(
            (row.lms_offer, row.lms_months, row.rate, row.price_list_rate), ("1 year", 12, 180.0, 180.0)
        )

    def test_a_permanent_duration_carries_zero_months(self):
        row = _Row(item_code=ITEM, custom_line_attributes={"lms_offer": "Permanent"})
        commerce.price_course_lines(_Quotation(row))
        self.assertEqual((row.lms_offer, row.lms_months, row.rate), ("Permanent", 0, 250.0))

    def test_the_other_lines_of_the_cart_are_left_as_they_are(self):
        plain = _Row(item_code="OTHER", rate=10, price_list_rate=10)
        gift = _Row(item_code="CARD", custom_line_attributes='{"gift_card_amount": 50}', rate=50)
        commerce.price_course_lines(_Quotation(plain, gift))
        self.assertEqual((plain.rate, plain.get("lms_offer")), (10, None))
        self.assertEqual((gift.rate, gift.get("lms_offer")), (50, None))

    def test_a_duration_the_table_no_longer_holds_leaves_the_line_at_its_article(self):
        row = _Row(
            item_code=ITEM, custom_line_attributes={"lms_offer": "10 years"}, rate=95, price_list_rate=95
        )
        commerce.price_course_lines(_Quotation(row))
        self.assertEqual((row.rate, row.get("lms_offer")), (95, None))

    def test_nothing_is_priced_before_the_fields_exist(self):
        row = _Row(item_code=ITEM, custom_line_attributes={"lms_offer": "1 year"}, rate=0)
        with patch.object(frappe.db, "has_column", return_value=False):
            commerce.price_course_lines(_Quotation(row))
        self.assertEqual((row.rate, row.get("lms_offer")), (0, None))


class TestCommeraCallsOurFunctions(unittest.TestCase):
    def test_the_app_declares_the_hooks(self):
        declared = {
            "commera_line_choices": hooks.commera_line_choices,
            "commera_line_checks": hooks.commera_line_checks,
            "commera_line_prices": hooks.commera_line_prices,
            "commera_items_not_shipped": hooks.commera_items_not_shipped,
        }
        self.assertEqual(
            declared,
            {
                "commera_line_choices": ["lms.lms.neoffice_commerce.get_course_line_choice"],
                "commera_line_checks": ["lms.lms.neoffice_commerce.check_course_line"],
                "commera_line_prices": ["lms.lms.neoffice_commerce.price_course_lines"],
                "commera_items_not_shipped": ["lms.lms.neoffice_commerce.courses_not_shipped"],
            },
        )
        for paths in declared.values():
            module, name = paths[0].rsplit(".", 1)
            self.assertTrue(callable(getattr(importlib.import_module(module), name)))

    def test_the_web_cart_of_the_shop_app_is_not_imported_by_the_new_functions(self):
        import inspect

        source = "".join(
            inspect.getsource(function)
            for function in (
                commerce._sold_by_durations,
                commerce._chosen_label,
                commerce._currency_refusal,
                commerce.get_course_line_choice,
                commerce.check_course_line,
                commerce.price_course_lines,
            )
        )
        imports = [line for line in source.splitlines() if line.strip().startswith(("from ", "import "))]
        self.assertEqual([line for line in imports if "webshop" in line], [])


# `exists` answers the name of the doctype, or None: a run with no database (a stand-in) answers neither.
COMMERA_IS_HERE = isinstance(frappe.db.exists("DocType", "Commera Cart"), str)


def make_a_course_with_durations():
    """The article, its price in the market, its shop page and the course that sells it by two durations."""
    from commera.localization.market_prices import MarketPrices

    prices = MarketPrices.current()
    if not frappe.db.exists("Item", ITEM):
        frappe.get_doc(
            {
                "doctype": "Item",
                "item_code": ITEM,
                "item_name": ITEM,
                "item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
                "stock_uom": "Nos",
                "is_stock_item": 0,
            }
        ).insert(ignore_permissions=True)
    if not frappe.db.exists("Item Price", {"item_code": ITEM, "price_list": prices.sale_price_list}):
        frappe.get_doc(
            {
                "doctype": "Item Price",
                "item_code": ITEM,
                "price_list": prices.sale_price_list,
                "price_list_rate": 95,
            }
        ).insert(ignore_permissions=True)
    if not frappe.db.exists("Website Item", {"item_code": ITEM}):
        frappe.get_doc(
            {
                "doctype": "Website Item",
                "item_code": ITEM,
                "web_item_name": ITEM,
                "published": 1,
                "route": "products/test-course-line",
            }
        ).insert(ignore_permissions=True)
    if not frappe.db.exists("LMS Course", {"neo_item": ITEM}):
        frappe.get_doc(
            {
                "doctype": "LMS Course",
                "title": "_Test Course Line",
                "short_introduction": "A filmed programme",
                "description": "<p>A filmed programme</p>",
                "instructors": [{"instructor": "Administrator"}],
                "neo_item": ITEM,
                "neo_offers": [
                    {"label": "3 months", "months": 3, "price": 95},
                    {"label": "1 year", "months": 12, "price": 180},
                ],
            }
        ).insert(ignore_permissions=True)
    frappe.clear_cache()
    return prices


@unittest.skipUnless(COMMERA_IS_HERE, "the Commera shop is not on this site")
class TestACourseGoesThroughTheCommeraCart(FrappeTestCase):
    """A real course with its table of durations, a real Commera cart, and no app of the webshop."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.prices = make_a_course_with_durations()

    def cart(self, **line):
        cart = frappe.get_doc({"doctype": "Commera Cart", "cart_key": frappe.generate_hash(length=20)})
        cart.add_lines([{"item_code": ITEM, "qty": 1, **line}])
        return cart.insert(ignore_permissions=True)

    def test_each_duration_costs_its_price_in_the_cart(self):
        for label, price in (("3 months", 95), ("1 year", 180)):
            cart = self.cart(attributes={"lms_offer": label})
            self.assertEqual([line["rate"] for line in cart.get_priced_cart()["lines"]], [price], label)

    def test_a_line_with_no_duration_never_gets_into_the_cart(self):
        for attributes in (None, {"lms_offer": "10 years"}):
            with self.assertRaises(frappe.ValidationError, msg=repr(attributes)):
                self.cart(attributes=attributes)

    def test_the_quotation_keeps_the_marks_the_invoice_reads(self):
        cart = self.cart(attributes={"lms_offer": "1 year"})
        quotation = cart.get_quotation_preview()
        row = quotation.items[0]
        self.assertEqual((row.lms_offer, row.lms_months, row.rate), ("1 year", 12, 180))

    def test_the_page_of_the_course_offers_its_durations_to_the_theme(self):
        from commera.line_choices import get_line_choice_of

        choice = get_line_choice_of({"variants": [{"id": ITEM}]})
        self.assertEqual([o["id"] for o in choice["options"]], ["3 months", "1 year"])

    def test_only_what_sells_a_course_is_carried_by_no_parcel(self):
        """Read both ways: the course names its article, or (the older sales) the article its course."""
        sold = [item for item in frappe.get_all("LMS Course", pluck="neo_item") if item]
        plain, older = frappe.get_all(
            "Item", filters={"name": ["not in", sold], "lms_course": ["is", "not set"]}, limit=2, pluck="name"
        )
        frappe.db.set_value("Item", older, "lms_course", frappe.db.get_value("LMS Course", {"neo_item": ITEM}))

        self.assertEqual(set(commerce.courses_not_shipped([ITEM, plain, older, None])), {ITEM, older})
        self.assertEqual(commerce.courses_not_shipped([]), {})

    def test_the_cart_of_a_course_asks_for_no_delivery(self):
        """The shop offered three ways to have a filmed course delivered (2026-12-28)."""
        from commera.checkout.delivery import get_cart_shipping_options

        quotation = self.cart(attributes={"lms_offer": "1 year"}).get_quotation_preview()
        self.assertEqual(get_cart_shipping_options(quotation), {"options": [], "nothing_to_ship": True})
