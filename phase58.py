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
            Path("results/phase58"), 5801, ("phase5", "phase55", "phase56", "phase57")
        )
    else:
        from fresh58 import OUT, selected_rows
        from repair58 import lift

        if step == "benchmark":
            from bench57 import benchmark

            benchmark(OUT, selected_rows, lift)
        else:
            from audit57 import main

            main(OUT, lift, selected_rows)
