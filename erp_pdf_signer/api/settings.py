# Copyright (c) 2026, XLURSELF and contributors
# License: MIT

from __future__ import annotations

import frappe
from frappe import _

from erp_pdf_signer.utils.pdf_signer import check_pfx_certificate


@frappe.whitelist()
def validate_pfx_certificate(pfx_file=None, pfx_password=None):
	"""Validate PFX file and password from PDF Signing Settings form."""
	frappe.only_for(("System Manager", "Accounts Manager"))

	if not pfx_file:
		return _result(False, "Not Validated", _("Upload a PFX certificate file first."))

	# A masked value ("********") means the password was not re-typed; use the stored one.
	if isinstance(pfx_password, str) and pfx_password and set(pfx_password) <= {"*"}:
		pfx_password = (
			frappe.utils.password.get_decrypted_password(
				"PDF Signing Settings", "PDF Signing Settings", "pfx_password", raise_exception=False
			)
			or ""
		)

	result = check_pfx_certificate(pfx_file, pfx_password)
	# Strip the non-serializable cryptography objects before returning to the client.
	for internal_key in ("key", "cert", "othercerts"):
		result.pop(internal_key, None)
	return result


def _result(valid, status, message, subject=None, valid_till=None):
	return {
		"valid": valid,
		"certificate_validation_status": status,
		"certificate_validation_message": message,
		"certificate_subject": subject,
		"certificate_valid_till": valid_till,
	}


@frappe.whitelist()
def test_tsa_connectivity(timestamp_url=None):
	"""Send a real RFC 3161 TimeStampReq to the TSA and report the result.

	A browser GET to a TSA URL always returns 404 — TSAs only accept POSTs
	with `Content-Type: application/timestamp-query`. This method does the
	real POST so admins can verify reachability from the Frappe server.
	"""
	frappe.only_for(("System Manager", "Accounts Manager"))

	url = (timestamp_url or "").strip()
	if not url:
		settings = frappe.get_single("PDF Signing Settings")
		url = (settings.timestamp_url or "").strip()

	if not url:
		return {"ok": False, "message": _("No TSA URL configured.")}

	import os
	import time
	import urllib.error
	import urllib.request

	from asn1crypto import algos, core, tsp
	from cryptography.hazmat.primitives import hashes

	# Minimal TimeStampReq over a sha256 digest of a fixed sentinel; only the
	# reply's well-formedness matters, not the token itself.
	digest = hashes.Hash(hashes.SHA256())
	digest.update(b"erp_pdf_signer-tsa-connectivity-probe")
	hashed = digest.finalize()

	req = tsp.TimeStampReq(
		{
			"version": 1,
			"message_imprint": tsp.MessageImprint(
				{
					"hash_algorithm": algos.DigestAlgorithm({"algorithm": "sha256"}),
					"hashed_message": hashed,
				}
			),
			"nonce": core.Integer(int.from_bytes(os.urandom(8), "big")),
			"cert_req": True,
		}
	)

	http_request = urllib.request.Request(
		url,
		data=req.dump(),
		headers={
			"Content-Type": "application/timestamp-query",
			"User-Agent": "erp_pdf_signer/test_tsa",
		},
	)

	t0 = time.monotonic()
	try:
		with urllib.request.urlopen(http_request, timeout=15) as resp:
			body = resp.read()
			status_code = resp.status
			content_type = resp.headers.get("Content-Type", "")
	except urllib.error.HTTPError as exc:
		return {
			"ok": False,
			"url": url,
			"message": _("HTTP {0} from TSA: {1}").format(exc.code, exc.reason),
		}
	except urllib.error.URLError as exc:
		return {
			"ok": False,
			"url": url,
			"message": _("Could not reach TSA: {0}").format(exc.reason),
		}
	except Exception as exc:
		return {
			"ok": False,
			"url": url,
			"message": _("Unexpected error: {0}: {1}").format(type(exc).__name__, exc),
		}

	latency_ms = int((time.monotonic() - t0) * 1000)

	if "application/timestamp-reply" not in (content_type or "").lower():
		return {
			"ok": False,
			"url": url,
			"http_status": status_code,
			"content_type": content_type,
			"latency_ms": latency_ms,
			"message": _(
				"Server responded but Content-Type is '{0}', not 'application/timestamp-reply'. "
				"This URL does not appear to be a real RFC 3161 TSA endpoint."
			).format(content_type or "unknown"),
		}

	# Parse the reply to surface the TSA name (signer subject from the token).
	tsa_name = None
	try:
		ts_resp = tsp.TimeStampResp.load(body)
		pki_status = ts_resp["status"]["status"].native
		if pki_status not in ("granted", "granted_with_mods"):
			return {
				"ok": False,
				"url": url,
				"http_status": status_code,
				"latency_ms": latency_ms,
				"message": _("TSA rejected the request: status={0}").format(pki_status),
			}
		signed_data = ts_resp["time_stamp_token"]["content"]
		signer_info = signed_data["signer_infos"][0]
		tsa_name = signer_info["sid"].chosen["issuer"].human_friendly
	except Exception:
		# Reply is correct content-type but unparseable — still treat as reachable.
		pass

	return {
		"ok": True,
		"url": url,
		"http_status": status_code,
		"content_type": content_type,
		"latency_ms": latency_ms,
		"response_bytes": len(body),
		"tsa_name": tsa_name,
		"message": _("TSA reachable. HTTP {0}, {1} ms, {2} bytes.").format(
			status_code, latency_ms, len(body)
		),
	}