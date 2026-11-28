#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
for clip in media/drawer/front.mp4 media/drawer/side.mp4 media/fold/overhead.mp4; do
  ffmpeg -v error -y -i "$clip" -filter_complex_threads 1 \
    -filter_complex 'fps=8,scale=420:420:force_original_aspect_ratio=decrease:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4' \
    -loop 0 "${clip%.mp4}.gif"
done
