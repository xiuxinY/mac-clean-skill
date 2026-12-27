#!/bin/bash
set -eu
exec python3 -IB "$(dirname "$0")/storage.py" "$@"
