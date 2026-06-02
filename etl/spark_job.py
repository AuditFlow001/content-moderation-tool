import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from shared.logger import get_logger

logger = get_logger("etl")


def run():
    logger.info("ETL job started")
    logger.info("ETL job complete")


if __name__ == "__main__":
    run()
