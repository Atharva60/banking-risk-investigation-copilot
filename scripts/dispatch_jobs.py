"""Recover durable queue submissions without starting the API or calling a model."""

import argparse
import logging

from app.services.investigation_service import DispatchLoop, InvestigationService


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    service = InvestigationService()
    if args.once:
        print("Pending jobs dispatched:", service.dispatch_pending())
        return
    dispatcher = DispatchLoop(service)
    dispatcher.start()
    print("Dispatch recovery running. Press Control+C to stop.", flush=True)
    try:
        while not dispatcher.stopped.wait(1):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        dispatcher.stop()


if __name__ == "__main__":
    main()
