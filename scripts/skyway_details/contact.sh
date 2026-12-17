#!/bin/bash
set -euo pipefail
host=${A380_RENDER_HOST:?Set A380_RENDER_HOST to the SSH host for Linux rendering}
remote=${A380_RENDER_DIR:?Set A380_RENDER_DIR to the repository on that host}
[[ $host =~ ^[a-zA-Z0-9][a-zA-Z0-9@._-]*$ && $remote =~ ^[a-zA-Z0-9_/][a-zA-Z0-9_/.-]*$ ]] || exit 2
work=qa/skyway/contact-${1:?name}
[[ ${DETAIL_SAMPLES:-256} =~ ^[1-9][0-9]*$ ]]
for name in "$@"; do
  [[ $name =~ ^(engine|cockpit|cabin|cargo|crew)$ ]]
done
ssh "$host" "mkdir -p $remote/$work"
rsync -at scripts/skyway_details/contact.{py,comp} "${host}:$remote/$work/"
for name in "$@"; do
  rsync -at "qa/skyway/details/$name".{meta,raw} "${host}:$remote/$work/"
done
ssh "$host" "$remote/scripts/rt/run-local nice -n 15 env OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 DETAIL_WORK=$work DETAIL_SAMPLES=${DETAIL_SAMPLES:-256} python $work/contact.py $*"
for name in "$@"; do
  rsync -at "${host}:$remote/$work/$name.ao" qa/skyway/details/
done
