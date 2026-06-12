import json


class MatchingAgent:
    def __init__(self, extracted_docs):
        self.docs = extracted_docs
        self.matches = []
        self.mismatches = []

    def get_field(self, doc_type, field_name):
        for doc in self.docs:
            if doc["doc_type"] == doc_type:
                for field in doc["fields"]:
                    if field["field"] == field_name:
                        return field
        return None

    def normalize(self, value):
        if value is None:
            return None
        return str(value).strip().lower().replace(",", "")

    def compare_fields(self, field_name, doc1_type, doc2_type):
        field1 = self.get_field(doc1_type, field_name)
        field2 = self.get_field(doc2_type, field_name)

        value1 = field1["value"] if field1 else None
        value2 = field2["value"] if field2 else None

        if not value1 or not value2:
            self.mismatches.append({
                "field": field_name,
                "expected": value1,
                "actual": value2,
                "message": f"{field_name} is missing in one of the documents"
            })
            return

        if self.normalize(value1) == self.normalize(value2):
            self.matches.append(
                f"{field_name} matches between {doc1_type} and {doc2_type}"
            )
        else:
            self.mismatches.append({
                "field": field_name,
                "expected": value1,
                "actual": value2,
                "message": f"{field_name} does not match between {doc1_type} and {doc2_type}"
            })

    def validate(self):
        self.compare_fields(
            "amount",
            "letter_of_credit",
            "commercial_invoice"
        )

        self.compare_fields(
            "currency",
            "letter_of_credit",
            "commercial_invoice"
        )

        self.compare_fields(
            "beneficiary",
            "letter_of_credit",
            "commercial_invoice"
        )

        self.compare_fields(
            "applicant",
            "letter_of_credit",
            "commercial_invoice"
        )

        self.compare_fields(
            "port_of_loading",
            "letter_of_credit",
            "bill_of_lading"
        )

        self.compare_fields(
            "port_of_discharge",
            "letter_of_credit",
            "bill_of_lading"
        )

        self.compare_fields(
            "goods_description",
            "letter_of_credit",
            "commercial_invoice"
        )

        self.compare_fields(
            "goods_description",
            "letter_of_credit",
            "bill_of_lading"
        )

        status = "passed"

        if self.mismatches:
            status = "failed"

        return {
            "status": status,
            "matches": self.matches,
            "mismatches": self.mismatches
        }


def run_matching_check(extracted_docs_path, output_path):
    with open(extracted_docs_path, "r", encoding="utf-8") as f:
        docs = json.load(f)

    agent = MatchingAgent(docs)
    result = agent.validate()

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print(f"Match results saved to {output_path}")

    return result


if __name__ == "__main__":
    run_matching_check(
        "runs/run_001/extracted_docs.json",
        "runs/run_001/match_result.json"
    )