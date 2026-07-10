# Copyright (c) 2026, XLURSELF and contributors
# License: MIT

import frappe


def after_install():
	"""Create default PDF Signing Settings single record."""
	if not frappe.db.exists("DocType", "PDF Signing Settings"):
		return

	defaults = {
		"enabled": 0,
		"default_print_format": "OM Sales Invoice V.02",
		"certificate_location": "Gurugram, Haryana, India",
		"signing_reason": "Digitally signed invoice",
		"signature_page": "Last Page",
		"signature_box_x1": 340,
		"signature_box_y1": 45,
		"signature_box_x2": 555,
		"signature_box_y2": 130,
	}

	for field, value in defaults.items():
		frappe.db.set_single_value("PDF Signing Settings", field, value)

	frappe.db.commit()
