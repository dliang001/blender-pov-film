#!/bin/bash
# Run from a dedicated work copy. Never render into an installed skill.
set -euo pipefail
cd "$(dirname "$0")"
export FILM_SCALE=100 CYCLES_METAL_GROW_PERCENT=0 LOT=50 PY="$PWD/.venv/bin/python"
B="$PWD/build"
bl(){ blender -b --factory-startup --python-exit-code 1 -P src/render.py -- "$B/exr" "$1" "$2" 1 0; }
unset POV_COMPARE
case ${1:-help} in
  bird-look|bird|bird-qa)
    [[ -x $PY ]] || { echo 'Run bash run.sh init first'; exit 1; }
    mkdir -p "$B"
    mkdir "$B/.busy" || { echo 'Build busy'; exit 1; }
    trap 'rmdir "$B/.busy"' EXIT
    case $1 in
      bird-look) "$PY" bird_run.py look ;;
      bird) "$PY" bird_run.py render ;;
      bird-qa) "$PY" bird_run.py qa ;;
    esac
    ;;
  weather)
    [[ -x $PY ]] || { echo 'Run bash run.sh init first'; exit 1; }
    mkdir -p "$B"
    mkdir "$B/.busy" || { echo 'Build busy'; exit 1; }
    trap 'rmdir "$B/.busy"' EXIT
    shift
    "$PY" src/weather.py "$@"
    ;;
  init)
    for bin in uv blender ffmpeg ffprobe caffeinate; do command -v "$bin"; done
    [[ $(uname -sm) == 'Darwin arm64' ]] || { echo 'This example requires Apple Silicon macOS.'; exit 1; }
    df -h .
    blender -b --factory-startup --python-exit-code 1 --python-expr "import bpy, OpenImageIO, PyOpenColorIO; p=bpy.context.preferences.addons['cycles'].preferences; dev=[d.name for d in p.get_devices_for_type('METAL') if d.type=='METAL'];print('Metal:',dev);assert dev"
    if [[ ! -x $PY ]]; then uv venv --python 3.12 .venv; fi
    uv pip install --python "$PY" -r requirements.txt
    "$PY" -c 'import numpy,scipy,skimage,cv2,numba,OpenEXR;print("Python deps OK")'
    ;;
  assets|look|proof|render|compare)
    [[ -x $PY ]] || { echo 'Run bash run.sh init first'; exit 1; }
    mkdir -p "$B"
    mkdir "$B/.busy" || { echo 'Build busy. Check active workers before removing a stale build/.busy'; exit 1; }
    trap 'rmdir "$B/.busy"' EXIT
    "$PY" audit.py guard
    if [[ $1 == assets ]]; then
      bash assets.sh
      "$PY" audit.py status
    else
      "$PY" audit.py status
      case $1 in
        compare)
          bl 279 326; bl 327 374
          "$PY" audit.py compare
          "$PY" compare.py
          ;;
        look) bl 165,310,600,60,690,843 899; "$PY" checkshots.py ;;
        proof)
          # Split into two explicit ranges below the 50-frame batch limit.
          bl 0 44; bl 45 83
          "$PY" audit.py proof
          mkdir -p "$B/proof"
          "$PY" src/post.py "$B/exr" "$B/proof" 0 80 1 5
          ffmpeg -v error -y -framerate 30 -i "$B/proof/p%04d.png" -frames:v 81 -an -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart "$B/proof.mp4"
          "$PY" audit.py clip
          ;;
        render) "$PY" audit.py exr; "$PY" -u produce.py ;;
      esac
    fi
    ;;
  status) "$PY" audit.py status ;;
  qa) "$PY" produce.py --qa ;;
  *) echo 'Usage: bash run.sh {init|assets|weather|look|proof|compare|status|render|qa|bird-look|bird|bird-qa}'; exit 2 ;;
esac