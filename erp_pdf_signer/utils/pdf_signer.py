# Copyright (c) 2026, XLURSELF and contributors
# License: MIT

from __future__ import annotations

import io
from datetime import datetime

import frappe
from cryptography.hazmat import backends
from cryptography.hazmat.primitives.serialization import pkcs12
from endesive.pdf import cms
from frappe import _
from frappe.utils.file_manager import get_file_path
from PyPDF2 import PdfReader


def get_signing_settings():
	settings = frappe.get_single("PDF Signing Settings")
	if not settings.enabled:
		frappe.throw("PDF Signing is disabled. Enable it in PDF Signing Settings.")
	if not settings.pfx_file:
		frappe.throw("Upload a PFX certificate in PDF Signing Settings.")
	if not _settings_pfx_is_valid(settings):
		frappe.throw("Validate the PFX certificate in PDF Signing Settings before signing.")
	return settings


def _settings_pfx_is_valid(settings) -> bool:
	if settings.certificate_validation_status == "Valid":
		return True
	return check_pfx_certificate(settings.pfx_file, settings.get_password("pfx_password")).get("valid")


def get_pfx_bytes(settings) -> bytes:
	return get_pfx_bytes_from_url(settings.pfx_file)


def get_pfx_bytes_from_url(pfx_file: str) -> bytes:
	file_path = get_file_path(pfx_file)
	if not file_path:
		frappe.throw(_("Unable to resolve PFX certificate file path."))
	with open(file_path, "rb") as handle:
		return handle.read()


def load_pfx_credentials(pfx_bytes: bytes, password: str | None):
	result = check_pfx_bytes(pfx_bytes, password)
	if not result["valid"]:
		frappe.throw(result["certificate_validation_message"])
	return result["key"], result["cert"], result["othercerts"]


def check_pfx_certificate(pfx_file: str, password: str | None = None) -> dict:
	try:
		pfx_bytes = get_pfx_bytes_from_url(pfx_file)
	except Exception:
		return _validation_result(
			False,
			"Invalid",
			_("Unable to resolve PFX certificate file path."),
		)
	return check_pfx_bytes(pfx_bytes, password)


def check_pfx_bytes(pfx_bytes: bytes, password: str | None) -> dict:
	normalized_password = (password or "").strip()

	if normalized_password:
		try:
			return _build_valid_result(
				_load_pfx(pfx_bytes, normalized_password.encode("utf-8"))
			)
		except (ValueError, TypeError):
			if _can_open_without_password(pfx_bytes):
				return _validation_result(
					False,
					"Invalid",
					_(
						"This PFX file is not password-protected. Clear the PFX Password field, then validate again."
					),
				)
			return _validation_result(
				False,
				"Invalid",
				_("Invalid PFX password or corrupt certificate file."),
			)

	for password_bytes in (b"", None):
		try:
			return _build_valid_result(_load_pfx(pfx_bytes, password_bytes), no_password=True)
		except (ValueError, TypeError):
			continue

	return _validation_result(
		False,
		"Invalid",
		_("Invalid PFX password or corrupt certificate file."),
	)


def _load_pfx(pfx_bytes: bytes, password):
	key, cert, othercerts = pkcs12.load_key_and_certificates(
		pfx_bytes,
		password,
		backends.default_backend(),
	)
	if not key or not cert:
		raise ValueError("Missing private key or certificate")
	return key, cert, othercerts


def _can_open_without_password(pfx_bytes: bytes) -> bool:
	for password_bytes in (b"", None):
		try:
			key, cert, _othercerts = _load_pfx(pfx_bytes, password_bytes)
			return bool(key and cert)
		except (ValueError, TypeError):
			continue
	return False


def _build_valid_result(credentials, no_password=False):
	key, cert, othercerts = credentials
	not_after = getattr(cert, "not_valid_after_utc", None) or cert.not_valid_after
	valid_till = not_after.date().isoformat() if not_after else None
	message = (
		_("PFX certificate verified (no password required).")
		if no_password
		else _("PFX certificate and password verified successfully.")
	)

	return {
		"valid": True,
		"certificate_validation_status": "Valid",
		"certificate_validation_message": message,
		"certificate_subject": cert.subject.rfc4514_string(),
		"certificate_valid_till": valid_till,
		"key": key,
		"cert": cert,
		"othercerts": list(othercerts or []),
	}


def _validation_result(valid, status, message):
	return {
		"valid": valid,
		"certificate_validation_status": status,
		"certificate_validation_message": message,
		"certificate_subject": None,
		"certificate_valid_till": None,
		"key": None,
		"cert": None,
		"othercerts": [],
	}


def get_signature_page_index(pdf_bytes: bytes, page_option: str) -> int:
	if page_option == "First Page":
		return 0

	reader = PdfReader(io.BytesIO(pdf_bytes))
	page_count = len(reader.pages)
	if page_count <= 0:
		frappe.throw("Unable to read PDF pages for signing.")
	return page_count - 1


def sign_pdf_bytes(pdf_bytes: bytes, settings) -> bytes:
	pfx_bytes = get_pfx_bytes(settings)
	pfx_password = settings.get_password("pfx_password")
	key, cert, othercerts = load_pfx_credentials(pfx_bytes, pfx_password)

	signature_box = (
		int(settings.signature_box_x1 or 340),
		int(settings.signature_box_y1 or 45),
		int(settings.signature_box_x2 or 555),
		int(settings.signature_box_y2 or 130),
	)

	signature_page = get_signature_page_index(pdf_bytes, settings.signature_page or "Last Page")

	now = frappe.utils.now_datetime().astimezone()
	tz_offset = _format_tz_offset(now)
	signing_date = now.strftime("D:%Y%m%d%H%M%S") + tz_offset
	pretty_date = now.strftime("%Y.%m.%d %H:%M:%S ") + tz_offset

	contact = settings.contact_email or frappe.session.user
	reason = settings.signing_reason or "Digitally signed invoice"
	location = settings.certificate_location or ""
	signer_name = (settings.signer_name or "").strip() or _cert_cn(cert)

	# Long names wrap automatically to fit the signature box width.
	display_lines = [f"Digitally signed by {signer_name}", f"Date: {pretty_date}"]

	appearance = {
		"display": "\n".join(display_lines),
		"outline": [0, 0, 0],
		"border": 0,
	}

	if settings.signature_image:
		try:
			image_path = get_file_path(settings.signature_image)
			if image_path:
				appearance["icon"] = image_path
		except Exception:
			# Fall back to text-only if the image path cannot be resolved.
			pass

	signature_meta = {
		# Reserve 32 KB for the signature to accommodate a TSA token plus LTV
		# (OCSP/CRL) data and avoid "signature too long" errors from larger tokens.
		"aligned": 32768,
		"sigflags": 3,
		"sigflagsft": 132,
		"sigpage": signature_page,
		"sigbutton": True,
		"sigfield": "ERPNextSignature",
		"auto_sigfield": True,
		"sigandcertify": False,
		"signaturebox": signature_box,
		# Maps to the PDF signature dictionary entries (/Name, /Reason, /Location,
		# /ContactInfo) shown in Adobe Reader's Signature Panel.
		"name": signer_name,
		"contact": contact,
		"location": location,
		"signingdate": signing_date,
		"reason": reason,
		"application": "ERPNext",
		"signature_appearance": appearance,
	}

	# Embed an RFC 3161 timestamp token from a TSA so Adobe reports a verified
	# signing time rather than "signing time is from the signer's computer".
	timestamp_url = None
	if getattr(settings, "enable_timestamp", 0) and getattr(settings, "timestamp_url", None):
		timestamp_url = settings.timestamp_url.strip() or None

	try:
		# cms.sign returns only the incremental update segment; the full signed
		# PDF is the original bytes followed by that segment.
		appended = cms.sign(
			pdf_bytes,
			signature_meta,
			key,
			cert,
			othercerts,
			"sha256",
			timestampurl=timestamp_url,
		)
		return pdf_bytes + appended
	except Exception as exc:
		# If the TSA is unreachable, retry once without the timestamp so signing
		# still succeeds, warning the user that LTV quality is degraded.
		if timestamp_url:
			frappe.log_error(title="PDF Signing TSA Timestamp Failed", message=str(exc))
			frappe.msgprint(
				_("Could not reach the timestamp authority ({0}). Signing without TSA timestamp — Adobe will show 'signing time from signer's computer'.").format(timestamp_url),
				indicator="orange",
				alert=True,
			)
			try:
				appended = cms.sign(pdf_bytes, signature_meta, key, cert, othercerts, "sha256")
				return pdf_bytes + appended
			except Exception as exc2:
				frappe.log_error(title="PDF Signing Failed (no TSA)")
				frappe.throw(f"PDF signing failed. Check PFX file and password. ({exc2})")
		frappe.log_error(title="PDF Signing Failed")
		frappe.throw(f"PDF signing failed. Check PFX file and password. ({exc})")


def _format_tz_offset(dt) -> str:
	off = dt.utcoffset()
	if off is None:
		return "+00'00'"
	total = int(off.total_seconds())
	sign = "+" if total >= 0 else "-"
	total = abs(total)
	return f"{sign}{total // 3600:02d}'{(total % 3600) // 60:02d}'"


def _cert_cn(cert) -> str:
	from cryptography.x509.oid import NameOID

	try:
		attrs = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
		if attrs:
			return attrs[0].value
	except Exception:
		pass
	return cert.subject.rfc4514_string()


def generate_invoice_pdf(doc, print_format: str | None = None, letterhead: str | None = None) -> bytes:
	settings = frappe.get_single("PDF Signing Settings")
	print_format = print_format or settings.default_print_format
	if not print_format:
		frappe.throw("Set a Default Print Format in PDF Signing Settings.")

	letter_head_name = letterhead or settings.letter_head
	kwargs = {
		"doctype": doc.doctype,
		"name": doc.name,
		"print_format": print_format,
		"as_pdf": True,
	}
	if letter_head_name:
		kwargs["letterhead"] = letter_head_name
		kwargs["no_letterhead"] = 0

	return frappe.get_print(**kwargs)
