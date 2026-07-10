# Copyright (c) 2026, XLURSELF and contributors
# License: MIT

import frappe
from frappe import _
from frappe.model.document import Document

from erp_pdf_signer.utils.pdf_signer import check_pfx_certificate


class PDFSigningSettings(Document):
	def validate(self):
		self._reset_validation_status()

		# A freshly-uploaded PFX may not have a stored password row yet; treat a
		# missing password as blank rather than raising during save.
		pfx_password = self.get_password("pfx_password", raise_exception=False)

		if self.pfx_file:
			self._apply_validation_result(check_pfx_certificate(self.pfx_file, pfx_password))
		elif pfx_password:
			self.certificate_validation_status = "Not Validated"
			self.certificate_validation_message = _("Upload the PFX file to validate the certificate.")

		if not self.enabled:
			return

		if not self.pfx_file:
			frappe.throw(_("PFX Certificate File is required when signing is enabled."))
		if self.certificate_validation_status != "Valid":
			frappe.throw(
				_(self.certificate_validation_message or "PFX certificate validation failed."),
				title=_("Invalid Certificate"),
			)

	def _reset_validation_status(self):
		self.certificate_validation_status = "Not Validated"
		self.certificate_validation_message = None
		self.certificate_subject = None
		self.certificate_valid_till = None

	def _apply_validation_result(self, result):
		self.certificate_validation_status = result["certificate_validation_status"]
		self.certificate_validation_message = result["certificate_validation_message"]
		self.certificate_subject = result.get("certificate_subject")
		self.certificate_valid_till = result.get("certificate_valid_till")
