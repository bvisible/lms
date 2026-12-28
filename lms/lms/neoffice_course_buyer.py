# //// Neoffice — added file (no upstream equivalent)
"""Whoever buys a course in the shop finds it in an account, opened when they have none, and a letter leads there.

The account follows from the order, it is never a step of it: nothing is asked at the checkout and no password is chosen. The
way in is what the sign-in page writes to the address of the order, so whoever types somebody else's buys them a course.
"""

import frappe
from frappe import _
from frappe.translate import print_language
from frappe.utils import cint, format_date, validate_email_address

from lms.lms.utils import get_lms_route, get_lms_url

SAVE_POINT = "neoffice_course_buyer"


def open_account(invoice) -> str | None:
    """The account of a buyer who has none, made from what their order in the shop says of them. None for any other
    invoice: the contact of an invoice of the office keeps the books of a company, and never asked for a course."""
    email = (invoice.get("contact_email") or "").strip().lower()
    if not email or validate_email_address(email) != email or not _was_ordered_in_the_shop(invoice.name):
        return None

    frappe.db.savepoint(SAVE_POINT)
    try:
        return _make_account(email, invoice.get("contact_person"), invoice.get("language"))
    except Exception:
        # The money is in: an account that cannot be opened is told to the team, it does not refuse the payment.
        frappe.db.rollback(save_point=SAVE_POINT)
        frappe.log_error(
            f"LMS: no account for the buyer of {invoice.name}"[:140],
            frappe.get_traceback(),
        )
        return None


def _was_ordered_in_the_shop(invoice: str) -> bool:
    orders = frappe.get_all(
        "Sales Invoice Item", filters={"parent": invoice, "sales_order": ["is", "set"]}, pluck="sales_order"
    )
    return bool(orders) and bool(
        frappe.db.exists("Sales Order", {"name": ["in", orders], "order_type": "Shopping Cart"})
    )


def _make_account(email: str, contact: str | None, language: str | None) -> str:
    names = contact and frappe.db.get_value("Contact", contact, ["first_name", "last_name"], as_dict=True)
    role = frappe.db.get_single_value("Portal Settings", "default_role")
    user = frappe.new_doc("User")
    user.update(
        {
            "email": email,
            "first_name": (names and names.first_name) or email.split("@")[0],
            "last_name": names and names.last_name,
            "enabled": 1,
            "user_type": "Website User",
            "language": language,
            # The letter of the course says how to come in: a second one would ask for a password nobody needs.
            "send_welcome_email": 0,
        }
    )
    if role:
        user.append("roles", {"role": role})
    return user.insert(ignore_permissions=True).name


def tell_the_buyer(member: str, courses: list, language: str | None = None, new_account: bool = False):
    """The letter of the courses a payment has just opened. A job of its own, once the payment is saved: sending a letter
    saves whatever is under way."""
    user = frappe.get_doc("User", member)
    by_letter = cint(frappe.db.get_single_value("System Settings", "login_with_email_link"))
    # Nothing says the language of a job: without one the letter is in English.
    language = language or user.language or frappe.db.get_single_value("System Settings", "language")
    with print_language(language):
        opened = [_describe(course, member, new_account and by_letter) for course in courses]
        subject = _("Your course is open") if len(opened) == 1 else _("Your courses are open")
        frappe.sendmail(
            recipients=[member],
            subject=subject,
            template="neoffice_course_opened",
            header=[subject, "green"],
            retry=3,
            args={
                "first_name": user.first_name,
                "email": user.email,
                "courses": opened,
                "new_account": new_account,
                "password_link": _password_link(user, courses[0]) if new_account and not by_letter else None,
            },
        )


def _describe(course: str, member: str, opens_on_the_letter: bool) -> dict:
    until = frappe.db.get_value("LMS Enrollment", {"course": course, "member": member}, "access_valid_till")
    # The sign-in page lets through whoever is signed in. A new account has no password: its page opens on the other way in.
    link = f"login?redirect-to={_page_of(course)}" + ("#login-with-email-link" if opens_on_the_letter else "")
    return {
        "title": frappe.db.get_value("LMS Course", course, "title"),
        "until": format_date(until, "long") if until else None,
        "link": get_lms_url(link),
    }


def _password_link(user, course: str) -> str:
    """Where the sign-in page offers nothing but a password: the link to choose one, then the course."""
    frappe.cache.hset("redirect_after_login", user.name, _page_of(course))
    return user.reset_password()


def _page_of(course: str) -> str:
    return get_lms_route(f"courses/{course}")
