from frappe import _


def get_data():
	return [
		{
			"module_name": "ERP PDF Signer",
			"type": "module",
			"label": _("ERP PDF Signer"),
		},
		{
			"type": "doctype",
			"name": "PDF Signing Settings",
			"label": _("PDF Signing Settings"),
			"description": _("Configure PFX certificate and signing defaults"),
			"onboard": 1,
		},
	]
