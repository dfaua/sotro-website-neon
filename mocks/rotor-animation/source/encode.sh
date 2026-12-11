#!/bin/sh
# Combine rendered frames and sound in the scratch directory.
set -eu
work=${SOTRO_WORK:?Set SOTRO_WORK to the directory containing picture.mp4 and score.wav}
encode() {
    name=$1
    shift
    ffmpeg -loglevel error -y -i "$work/picture.mp4" -i "$work/score.wav" \
        "$@" -af volume=-3dB -c:a aac -movflags +faststart \
        -metadata title='Sotro — Rotor' "$work/$name.mp4"
}
encode Sotro-Circle -c:v copy -b:a 256k
encode Sotro-Circle-web -vf 'scale=1600:900:flags=lanczos,format=yuv420p' \
    -c:v libx264 -threads 4 -crf 17 -preset medium -b:a 192k
