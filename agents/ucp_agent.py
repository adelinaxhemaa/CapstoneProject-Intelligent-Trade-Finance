import json


class UCPAgent:
    def __init__(self, extracted_docs):
        self.docs = extracted_docs
        self.findings = []

    def get_field(self, doc_type, field_name):
        for doc in self.docs:
            if doc["doc_type"] == doc_type:
                for field in doc["fields"]:
                    if field["field"] == field_name:
                        return field
        return None

    def validate(self):
        # Check LC amount exists
        amount = self.get_field("letter_of_credit", "amount")

        if not amount or not amount["value"]:
            self.findings.append({
                "rule": "lc_amount_exists",
                "severity": "high",
                "message": "Letter of Credit amount is missing"
            })

        # Check beneficiary exists
        beneficiary = self.get_field(
            "letter_of_credit",
            "beneficiary"
        )

        if not beneficiary or not beneficiary["value"]:
            self.findings.append({
                "rule": "beneficiary_exists",
                "severity": "high",
                "message": "Beneficiary is missing from Letter of Credit"
            })

        # Check latest shipment date exists
        latest_shipment_date = self.get_field(
            "letter_of_credit",
            "latest_shipment_date"
        )

        if not latest_shipment_date or not latest_shipment_date["value"]:
            self.findings.append({
                "rule": "latest_shipment_date_exists",
                "severity": "medium",
                "message": "Latest shipment date is missing"
            })

        status = "passed"

        if self.findings:
            status = "failed"

        return {
            "status": status,
            "findings": self.findings
        }


def run_ucp_check(
    extracted_docs_path,
    output_path
):
    with open(extracted_docs_path, "r", encoding="utf-8") as f:
        docs = json.load(f)

    agent = UCPAgent(docs)

    result = agent.validate()

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print(f"UCP results saved to {output_path}")

    return result


if __name__ == "__main__":
    run_ucp_check(
           "runs/run_001/extracted_docs.json",
    "runs/run_001/ucp_result.json"
)
    

