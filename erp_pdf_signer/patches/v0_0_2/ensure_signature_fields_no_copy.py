import frappe


SALES_INVOICE_SIGNATURE_FIELDS = (
	"Sales Invoice-custom_digital_signature_section",
	"Sales Invoice-custom_digitally_signed",
	"Sales Invoice-custom_signed_invoice_pdf",
	"Sales Invoice-custom_signed_on",
	"Sales Invoice-custom_signed_by",
)


def execute():
	"""Prevent signature state from carrying to duplicated Sales Invoices."""
	for custom_field_name in SALES_INVOICE_SIGNATURE_FIELDS:
		if frappe.db.exists("Custom Field", custom_field_name):
			frappe.db.set_value("Custom Field", custom_field_name, "no_copy", 1, update_modified=False)
