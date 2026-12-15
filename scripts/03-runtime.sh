#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
python3 "$(dirname "$0")/runtime.py" "$@"
