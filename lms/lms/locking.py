import frappe
from frappe.query_builder.functions import Count


def locked_count(doctype: str, filters: dict) -> int:
	"""COUNT(*) as a locking read, so it sees rows committed after this transaction's
	snapshot. It locks the scanned index range: filter on indexed columns, and call it
	after this transaction's own insert, or its gap lock can deadlock with a writer."""
	query = frappe.qb.get_query(doctype, filters=filters, fields=Count("*"), for_update=True)
	return query.run()[0][0]


# //// Neoffice — `index` is ours: see the comment in the body
def locked_get_all(doctype: str, filters: dict, fields: list[str], index: str | None = None) -> list[dict]:
	"""locked_count's rows, for when the filters must stay narrow enough to pick one
	index and the rest of the condition is applied in Python."""
	query = frappe.qb.get_query(doctype, filters=filters, fields=fields, for_update=True)
	# //// Neoffice — added `index`: the index whose rows are locked is named, not left to the optimizer. On a small
	# //// table MariaDB reads through any index that fits, and locks the rows it reads: it took the one on `course`
	# //// alone, so two learners who finished a lesson of the same course at the same moment locked each other's rows
	# //// and one of them got a deadlock error (innodb_print_all_deadlocks: "index course of table LMS Course Progress").
	if index and frappe.db.db_type == "mariadb":
		query = query.force_index(index)
	return query.run(as_dict=True)
