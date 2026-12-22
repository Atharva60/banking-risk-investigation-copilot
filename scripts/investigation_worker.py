"""Run the local investigation worker (real Gemini calls for new jobs)."""

import logging

from app.services.queue_service import get_queue_url
from app.worker import InvestigationWorker


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    worker = InvestigationWorker(get_queue_url())
    print("Worker listening. Press Control+C to stop.", flush=True)
    while True:
        worker.poll_once()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nWorker stopped; unfinished work resumes after its lease expires.")
