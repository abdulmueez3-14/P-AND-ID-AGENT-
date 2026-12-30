"""Commands for local paired evaluation or public CSV analysis."""

import argparse
from pathlib import Path

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["benchmark", "audit", "summary"])
    step = parser.parse_args().step
    if step == "summary":
        from summary57 import summarize

        summarize(
            Path("results/phase59"),
            5901,
            ("phase5", "phase55", "phase56", "phase57", "phase58"),
        )
    else:
        from fresh59 import OUT, selected_rows
        from repair59 import apply, policies

        if step == "benchmark":
            from bench57 import benchmark

            benchmark(OUT, selected_rows, policies)
        else:
            from audit57 import main

            main(OUT, policies, selected_rows, apply)
