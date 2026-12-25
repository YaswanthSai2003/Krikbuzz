"""Serve the API and the built web client on one local port."""

import argparse

import uvicorn

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run("backend.app.main:app", host=args.host, port=args.port, ws_per_message_deflate=False)
