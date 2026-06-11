import argparse
import json
from agents.intake_agent import IntakeAgent


def main():
    parser = argparse.ArgumentParser(description="Run trade finance intake setup.")
    parser.add_argument("--bundle", default="sample_bundle_001", help="Bundle folder name inside data/.")
    args = parser.parse_args()

    agent = IntakeAgent()
    context_packet = agent.run(args.bundle)
    print(json.dumps(context_packet, indent=2))


if __name__ == "__main__":
    main()
