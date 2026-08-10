import json
import unittest
from pathlib import Path


FIXTURE_PATH = Path(__file__).parents[1] / "fixtures" / "custom_field.json"


class TestCustomFieldFixture(unittest.TestCase):
	def test_sales_invoice_fields_are_not_copied(self):
		with FIXTURE_PATH.open(encoding="utf-8") as fixture_file:
			fixtures = json.load(fixture_file)

		sales_invoice_fields = [
			fixture for fixture in fixtures if fixture.get("dt") == "Sales Invoice"
		]
		self.assertTrue(sales_invoice_fields, "No Sales Invoice custom fields found")

		copyable_fields = [
			fixture.get("fieldname", fixture.get("name", "<unnamed>"))
			for fixture in sales_invoice_fields
			if fixture.get("no_copy") != 1
		]
		self.assertEqual(
			copyable_fields,
			[],
			f"Sales Invoice custom fields must set no_copy to 1: {copyable_fields}",
		)


if __name__ == "__main__":
	unittest.main()
