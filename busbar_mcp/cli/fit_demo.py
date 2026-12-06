import argparse
import json

from busbar_mcp.engineering.fit import compare_fit


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a local busbar fit comparison.")
    parser.add_argument("change_id", nargs="?", default="CR-4172")
    parser.add_argument("part_number", nargs="?", default="BB-218")
    args = parser.parse_args()
    try:
        result = compare_fit(args.change_id, args.part_number)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
