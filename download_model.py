#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download Eidak's MediaPipe HandLandmarker model.

The Tasks API needs a separate ``hand_landmarker.task`` asset. This script is
run by the source installer and by CI before packaging the Windows executable.
It downloads Google's official float16 model, verifies its SHA-256, and only
then atomically replaces the destination file. The app itself never downloads
anything at runtime.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import tempfile
import urllib.request

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
DEFAULT_OUTPUT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_model(output: str = DEFAULT_OUTPUT, force: bool = False) -> str:
    output = os.path.abspath(output)
    if os.path.exists(output) and not force:
        if sha256_file(output) == MODEL_SHA256:
            print(f"HandLandmarker model already present: {output}")
            return output
        print("Existing HandLandmarker model has an unexpected checksum; "
              "downloading a verified copy.")

    output_dir = os.path.dirname(output) or "."
    os.makedirs(output_dir, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        prefix=".hand_landmarker-", suffix=".task", dir=output_dir)
    try:
        request = urllib.request.Request(
            MODEL_URL, headers={"User-Agent": "Eidak model downloader"})
        digest = hashlib.sha256()
        with os.fdopen(fd, "wb") as destination:
            with urllib.request.urlopen(request, timeout=60) as response:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    destination.write(chunk)
                    digest.update(chunk)
        actual = digest.hexdigest()
        if actual != MODEL_SHA256:
            raise RuntimeError(
                "Downloaded HandLandmarker model checksum mismatch: "
                f"expected {MODEL_SHA256}, got {actual}")
        os.replace(temp_path, output)
    except Exception:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        raise

    print(f"Downloaded and verified HandLandmarker model: {output}")
    return output


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Download the MediaPipe HandLandmarker model for Eidak")
    parser.add_argument("--output", default=DEFAULT_OUTPUT,
                        help="destination path (default: hand_landmarker.task "
                             "next to this script)")
    parser.add_argument("--force", action="store_true",
                        help="download again even if a verified model exists")
    args = parser.parse_args(argv)
    try:
        download_model(args.output, force=args.force)
    except Exception as exc:
        print(f"Could not download the HandLandmarker model: {exc}",
              file=sys.stderr)
        print(f"Manual download: {MODEL_URL}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
