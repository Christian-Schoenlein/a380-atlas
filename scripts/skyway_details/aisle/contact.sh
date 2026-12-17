#!/bin/bash
# Run from the project root after node viewer/skyway/details/aisle/bake.mjs.
set -euo pipefail
host=${A380_RENDER_HOST:?Set A380_RENDER_HOST to the SSH host for Linux rendering}
remote=${A380_RENDER_DIR:?Set A380_RENDER_DIR to the repository on that host}
[[ $host =~ ^[a-zA-Z0-9][a-zA-Z0-9@._-]*$ && $remote =~ ^[a-zA-Z0-9_/][a-zA-Z0-9_/.-]*$ ]] || exit 2
work=qa/skyway/v4-aisle
samples=${DETAIL_SAMPLES:-512}
[[ $samples =~ ^[1-9][0-9]*$ ]]
ssh "$host" "mkdir -p $remote/$work"
rsync -at scripts/skyway_details/aisle/contact.{py,comp} "$work"/aisle.{geo,meta,raw} "${host}:$remote/$work/"
ssh "$host" "$remote/scripts/rt/run-local nice -n 15 env OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 DETAIL_WORK=$work DETAIL_SAMPLES=$samples python $work/contact.py"
rsync -at "${host}:$remote/$work/aisle.ao" "$work/"
