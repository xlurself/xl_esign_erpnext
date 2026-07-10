// Copyright (c) 2026, XLURSELF and contributors
// License: MIT

frappe.ui.form.on("PDF Signing Settings", {
	onload(frm) {
		frm.trigger("set_validation_indicator");
	},

	refresh(frm) {
		frm.set_intro(
			__(
				"Upload your .pfx file, type the password, then click Validate. " +
					"Validation also runs automatically when you save."
			)
		);
		frm.trigger("set_validation_indicator");
	},

	// Reset cached validation when the file or password changes.
	pfx_file(frm) {
		frm.trigger("reset_validation_fields");
	},

	pfx_password(frm) {
		frm.trigger("reset_validation_fields");
	},

	validate_now(frm) {
		if (!frm.doc.pfx_file) {
			frappe.show_alert({
				message: __("Upload a PFX certificate file first."),
				indicator: "orange",
			});
			return;
		}

		frappe.call({
			method: "erp_pdf_signer.api.settings.validate_pfx_certificate",
			args: {
				pfx_file: frm.doc.pfx_file,
				pfx_password: frm.doc.pfx_password || "",
			},
			freeze: true,
			freeze_message: __("Validating PFX certificate..."),
			callback(r) {
				const result = r.message || {};
				frm.set_value(
					"certificate_validation_status",
					result.certificate_validation_status || "Invalid"
				);
				frm.set_value(
					"certificate_validation_message",
					result.certificate_validation_message || ""
				);
				frm.set_value("certificate_subject", result.certificate_subject || "");
				frm.set_value("certificate_valid_till", result.certificate_valid_till || "");
				frm.trigger("set_validation_indicator");

				frappe.show_alert({
					message: result.certificate_validation_message,
					indicator: result.valid ? "green" : "red",
				});
			},
		});
	},

	test_tsa(frm) {
		if (!frm.doc.timestamp_url) {
			frappe.show_alert({
				message: __("Set a TSA URL first."),
				indicator: "orange",
			});
			return;
		}

		frappe.call({
			method: "erp_pdf_signer.api.settings.test_tsa_connectivity",
			args: { timestamp_url: frm.doc.timestamp_url },
			freeze: true,
			freeze_message: __("Probing TSA..."),
			callback(r) {
				const res = r.message || {};
				if (res.ok) {
					frappe.show_alert({
						message: __("TSA reachable ({0} ms)", [res.latency_ms]),
						indicator: "green",
					});
					const lines = [
						`<b>${__("TSA reachable")}</b>`,
						`URL: <code>${frappe.utils.escape_html(res.url)}</code>`,
						`HTTP: <code>${res.http_status}</code> &nbsp; ${__("Latency")}: <code>${res.latency_ms} ms</code>`,
						`${__("Response")}: <code>${res.response_bytes} bytes</code> &nbsp; <code>${frappe.utils.escape_html(res.content_type)}</code>`,
					];
					if (res.tsa_name) {
						lines.push(`${__("Signed by")}: <code>${frappe.utils.escape_html(res.tsa_name)}</code>`);
					}
					frappe.msgprint({
						title: __("TSA Connectivity"),
						indicator: "green",
						message: lines.join("<br>"),
					});
				} else {
					frappe.show_alert({
						message: res.message || __("TSA unreachable"),
						indicator: "red",
					});
					frappe.msgprint({
						title: __("TSA Unreachable"),
						indicator: "red",
						message: [
							`URL: <code>${frappe.utils.escape_html(res.url || frm.doc.timestamp_url)}</code>`,
							frappe.utils.escape_html(res.message || ""),
						].join("<br>"),
					});
				}
			},
		});
	},

	reset_validation_fields(frm) {
		frm.set_value("certificate_validation_status", "Not Validated");
		frm.set_value("certificate_validation_message", "");
		frm.set_value("certificate_subject", "");
		frm.set_value("certificate_valid_till", "");
		frm.trigger("set_validation_indicator");
	},

	set_validation_indicator(frm) {
		const status = frm.doc.certificate_validation_status;
		let indicator = "blue";

		if (status === "Valid") {
			indicator = "green";
		} else if (status === "Invalid") {
			indicator = "red";
		}

		frm.dashboard.clear_headline();
		if (status) {
			frm.dashboard.set_headline(
				`<span class="indicator ${indicator}">${frappe.utils.escape_html(status)}</span>`,
				status === "Valid" ? "green" : status === "Invalid" ? "red" : "blue"
			);
		}
	},
});
