#!/usr/bin/env bash
# Runs settings one after another (side by side is slower: they push each other out of the prompt cache), from a frozen copy of the code so edits can't mix in.
# ./grid.sh OUT "native json" SEEDS SPLIT [more eval options]
out=$1; configs=$2; seeds=$3; split=$4; shift 4
export PYTHONUTF8=1
root=$PWD; snap=runs/snap-$(basename "$out")-$split; mkdir -p "$snap" "$out"; cp -r lab "$snap/"
jobs=()
for s in $(seq 0 $((seeds-1))); do for c in $configs; do echo "$c $s"; done; done |
  xargs -P 1 -L 1 bash -c 'cd "'"$root/$snap"'" && python -m lab.evals --configs $0 --first-seed $1 --split '"$split"' --out "'"$root"'/runs/parts/'"$(basename "$out")-$split"'/$0-$1" '"$*"' > /dev/null'
cat runs/parts/$(basename "$out")-$split/*/runs.jsonl > "$out/runs.jsonl"
python -c "
import json,sys; from lab.evals import report
rows=sorted((json.loads(l) for l in open(sys.argv[1]+'/runs.jsonl',encoding='utf-8')),key=lambda r:(sys.argv[2].split().index(r['config']),r['seed']))
open(sys.argv[1]+'/report.md','w',encoding='utf-8').write(report(rows)); print(report(rows))" "$out" "$configs"
