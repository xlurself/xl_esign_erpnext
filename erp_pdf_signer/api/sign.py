# Copyright (c) 2026, XLURSELF and contributors
# License: MIT

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import now_datetime

from erp_pdf_signer.utils.pdf_signer import (
	generate_invoice_pdf,
	get_signing_settings,
	sign_pdf_bytes,
)


@frappe.whitelist()
def sign_sales_invoice(name, print_format=None, letterhead=None, replace=0):
	"""Generate, digitally sign, and attach a Sales Invoice PDF."""
	frappe.has_permission("Sales Invoice", doc=name, ptype="write", throw=True)

	doc = frappe.get_doc("Sales Invoice", name)
	if doc.docstatus != 1:
		frappe.throw(_("Sales Invoice must be submitted before digital signing."))

	settings = get_signing_settings()
	print_format = print_format or settings.default_print_format

	if doc.get("custom_digitally_signed") and not frappe.utils.cint(replace):
		frappe.throw(
			_("This invoice is already digitally signed. Enable Replace to sign again."),
			title=_("Already Signed"),
		)

	pdf_bytes = generate_invoice_pdf(doc, print_format=print_format, letterhead=letterhead)
	signed_pdf = sign_pdf_bytes(pdf_bytes, settings)

	signing_moment = now_datetime()
	# Timestamped file name so previously signed copies are retained as an audit trail.
	file_name = f"{doc.name}-signed-{signing_moment.strftime('%Y%m%d-%H%M%S')}.pdf"

	if doc.get("custom_signed_invoice_pdf") and frappe.utils.cint(replace):
		_unlink_previous_signed_file(doc)

	file_doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file_name,
			"attached_to_doctype": doc.doctype,
			"attached_to_name": doc.name,
			"attached_to_field": "custom_signed_invoice_pdf",
			"is_private": 1,
			"content": signed_pdf,
		}
	)
	file_doc.save(ignore_permissions=True)

	frappe.db.set_value(
		"Sales Invoice",
		doc.name,
		{
			"custom_digitally_signed": 1,
			"custom_signed_invoice_pdf": file_doc.file_url,
			"custom_signed_on": signing_moment,
			"custom_signed_by": frappe.session.user,
		},
		update_modified=False,
	)

	frappe.msgprint(_("Sales Invoice digitally signed and attached."), indicator="green", alert=True)

	return {
		"file_url": file_doc.file_url,
		"file_name": file_doc.file_name,
	}


def _unlink_previous_signed_file(doc):
	"""Detach the previous signed PDF from the field without deleting the File.

	The prior File doc and its bytes are retained for audit purposes; only the
	link in ``custom_signed_invoice_pdf`` is cleared so it no longer occupies
	the form's signed-PDF slot. The file stays available under the invoice's
	Attachments sidebar.
	"""
	old_url = doc.get("custom_signed_invoice_pdf")
	if not old_url:
		return

	old_name = frappe.db.get_value("File", {"file_url": old_url}, "name")
	if old_name:
		# Clearing attached_to_field retains the File doc and its bytes.
		frappe.db.set_value("File", old_name, "attached_to_field", None)
