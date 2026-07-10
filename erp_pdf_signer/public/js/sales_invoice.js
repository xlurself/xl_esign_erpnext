// Copyright (c) 2026, XLURSELF and contributors
// License: MIT

frappe.ui.form.on("Sales Invoice", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1 || frm.is_new()) {
			return;
		}

		if (!frm.doc.custom_digitally_signed) {
			frm.add_custom_button(__("Sign Digitally"), () => sign_invoice(frm), __("Actions"));
		} else {
			frm.add_custom_button(__("Re-sign Digitally"), () => sign_invoice(frm, 1), __("Actions"));
			frm.add_custom_button(__("Download Signed PDF"), () => download_signed_pdf(frm), __("Actions"));
		}
	},
});

function sign_invoice(frm, replace = 0) {
	frappe.call({
		method: "erp_pdf_signer.api.sign.sign_sales_invoice",
		args: {
			name: frm.doc.name,
			replace: replace,
		},
		freeze: true,
		freeze_message: __("Digitally signing invoice..."),
		callback() {
			frm.reload_doc();
		},
	});
}

function download_signed_pdf(frm) {
	if (!frm.doc.custom_signed_invoice_pdf) {
		frappe.msgprint(__("No signed PDF attached."));
		return;
	}
	window.open(frappe.urllib.get_full_url(frm.doc.custom_signed_invoice_pdf), "_blank");
}
