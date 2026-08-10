# Changelog

## 0.0.2 - 2026-08-10

- Enable `no_copy` on every Sales Invoice digital-signature custom field, including the section field.
- Add a migration patch so existing installations receive the corrected field property.
- Add a regression test that prevents future signature fields from being introduced without `no_copy`.

## 0.0.1

- Add PFX-based digital signing for submitted Sales Invoice PDFs.
