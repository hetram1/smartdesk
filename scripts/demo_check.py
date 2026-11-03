from scripts.evaluate import run_evaluation


if __name__ == "__main__":
    summary = run_evaluation("mandatory_examples.json", "mandatory_examples")
    if summary["failed"]:
        raise SystemExit(1)
