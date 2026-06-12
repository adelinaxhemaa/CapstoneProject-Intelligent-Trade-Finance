
import json


class FindingsAgent:
    def __init__(self, ucp_result, match_result):
        self.ucp_result = ucp_result
        self.match_result = match_result

    def generate_findings(self):
        findings = []

        # UCP findings
        for finding in self.ucp_result.get("findings", []):
            findings.append({
                "type": finding.get("rule", "ucp_rule"),
                "severity": finding.get("severity", "medium"),
                "message": finding.get("message", ""),
                "evidence": []
            })

        # Matching findings
        for mismatch in self.match_result.get("mismatches", []):
            findings.append({
                "type": "document_mismatch",
                "severity": "high",
                "message": mismatch.get("message", ""),
                "evidence": [
                    f"Field: {mismatch.get('field')}"
                ]
            })

        return {
            "findings": findings
        }


def run_findings_generation(
        ucp_result_path,
        match_result_path,
        output_path
):
    with open(ucp_result_path, "r", encoding="utf-8") as f:
        ucp_result = json.load(f)

    with open(match_result_path, "r", encoding="utf-8") as f:
        match_result = json.load(f)

    agent = FindingsAgent(
        ucp_result,
        match_result
    )

    findings = agent.generate_findings()

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(findings, f, indent=2)

    print(f"Findings saved to {output_path}")

    return findings


if __name__ == "__main__":
    run_findings_generation(
        "runs/run_001/ucp_result.json",
        "runs/run_001/match_result.json",
        "runs/run_001/findings.json"
    )
