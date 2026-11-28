"""Run the full pipeline: extract -> transform -> validate -> load."""
import logging
import time

from pipeline.extract import extract
from pipeline.load import load
from pipeline.transform import transform
from pipeline.validate import validate

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(name)-20s %(levelname)-7s %(message)s")
log = logging.getLogger("run_pipeline")


def main() -> None:
    start = time.time()
    frames = extract()
    df = transform(frames)
    df = validate(df)
    load(df)
    log.info("Pipeline finished in %.1fs", time.time() - start)


if __name__ == "__main__":
    main()
