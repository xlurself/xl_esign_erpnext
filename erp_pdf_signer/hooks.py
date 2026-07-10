app_name = "erp_pdf_signer"
app_title = "ERP PDF Signer"
app_publisher = "XLURSELF"
app_description = "Digital PDF signing for ERPNext invoices"
app_email = "info@xlurself.com"
app_license = "MIT"

# Client scripts loaded on specific DocType forms
doctype_js = {
	"Sales Invoice": "public/js/sales_invoice.js",
}

# Installation
after_install = "erp_pdf_signer.install.after_install"

# Custom fields shipped with the app
fixtures = [
	{
		"dt": "Custom Field",
		"filters": [
			[
				"name",
				"in",
				[
					"Sales Invoice-custom_digital_signature_section",
					"Sales Invoice-custom_digitally_signed",
					"Sales Invoice-custom_signed_invoice_pdf",
					"Sales Invoice-custom_signed_on",
					"Sales Invoice-custom_signed_by",
				],
			]
		],
	}
]
