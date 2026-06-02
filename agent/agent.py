import time
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from shared.logger import get_logger

logger = get_logger("agent")


def poll():
    logger.info("Agent started — polling SQS for messages")
    while True:
        logger.info("Polling...")
        time.sleep(10)


if __name__ == "__main__":
    poll()
