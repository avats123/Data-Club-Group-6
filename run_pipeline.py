"""Run the full pipeline: extract -> transform -> validate -> load (+ run log and input fingerprints)."""
import logging
import time

from pipeline.extract import extract, input_fingerprints
from pipeline.load import load, log_run
from pipeline.transform import transform
from pipeline.validate import validate

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(name)-20s %(levelname)-7s %(message)s")
log = logging.getLogger("run_pipeline")


def main() -> None:
    start = time.time()
    inputs = input_fingerprints()        # record exactly which raw files this run used
    frames = extract()
    df = transform(frames)
    df = validate(df)
    load(df)
    seconds = time.time() - start
    log_run(df, seconds, inputs)
    log.info("Pipeline finished in %.1fs", seconds)


if __name__ == "__main__":
    main()
