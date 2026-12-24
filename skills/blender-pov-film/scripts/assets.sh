#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"; export CYCLES_METAL_GROW_PERCENT=0 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
B=$PWD/build; PY=${PY:-$PWD/.venv/bin/python}; mkdir -p "$B"/{tex,geo,exr,frames,test}; cd src
bl(){ blender -b --factory-startup --python-exit-code 1 -P "$@"; }
if [[ ! -e $B/track.npz ]]; then
 ( "$PY" tex_leaf.py "$B/tex" && "$PY" geo_floor.py "$B/tex" "$B/geo" ground litter fern sorrel moss shroom acorn twigs crumbs ) & fl=$!
 ( "$PY" tex_bark.py "$B/tex" && "$PY" geo_hero.py "$B/tex" "$B/geo" trunk limb land cavity ) & tr=$!
 "$PY" geo_trees.py "$B/geo" oakA oakB oakC under under2 br0 br1 br2 sprays & trees=$!
 "$PY" geo_paw.py "$B/geo"
 bl lut.py -- "$B/agx.npz"
 wait "$tr"; wait "$fl"; wait "$trees"
 bl geo_pile.py -- 23 13
 cp "$B/geo/nest_23.npz" "$B/geo/nest.npz"
 "$PY" film.py "$B"
fi
bl sunmap.py