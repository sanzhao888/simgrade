#!/bin/bash
# Run a command for the 2D family inside the dev image, capped at 4 cores (box1 is shared).
#   scibench/twod/run.sh python -m scibench.twod.pipeline refs --procs 4
set -eu
cd "$(dirname "$0")/../.."
commit=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
exec docker run --rm --cpus 4 --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONPATH=/work \
  -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e SCIBENCH_COMMIT="$commit" \
  -v "$PWD:/work" -w /work scibench/gb-dev:0.1 "$@"
