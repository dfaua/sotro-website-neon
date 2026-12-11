# Sotro circular rotor animation

The Bell 412 turns overhead and its four blades draw the 72 rays of the circular Sotro mark. The nine-second film has a stereo soundtrack and runs at 60 fps.

| File | Use |
| --- | --- |
| [Sotro-Circle.mp4](Sotro-Circle.mp4) | 1920 × 1080 master |
| [Sotro-Circle-web.mp4](Sotro-Circle-web.mp4) | Smaller 1600 × 900 copy |
| [Sotro-Circle.svg](Sotro-Circle.svg) | Circle-clipped vector artwork |
| [Sotro-Circle.png](Sotro-Circle.png) | Transparent 2048 × 2048 artwork |

The repository keeps these assets under `mocks/`, outside the Vercel output directory. The website does not load them.

## How it works

The [original artwork](../assets/radial-logo-bundle/) uses a fine line and a thicker tapered stroke for each ray. Their lengths reveal the aircraft silhouette. At 4.00 seconds the blades begin tracing the 41° grid counterclockwise. Every five degrees, each blade leaves a pair of strokes in place. Each blade becomes its eighteenth ray at 5.81 seconds. A circular mask clips both layers to the original canvas diameter.

## Rebuild

Run the following commands from `mocks/rotor-animation/` on Linux. The renderer uses a C++17 compiler, Python 3.11 or newer, NumPy, SciPy, Pillow with WOFF2 support, and FFmpeg with libx264 and AAC. The copy of Karla in `source/` includes its [font license](source/OFL.txt).

```sh
export SOTRO_WORK="$(mktemp -d)"
g++ -O3 -ffast-math -march=native -std=c++17 -fPIC -shared source/studio.cpp -o "$SOTRO_WORK/studio.so"
python3 source/plates.py
python3 source/export.py
python3 source/sound.py
sh source/encode.sh
python3 source/check.py "$SOTRO_WORK/Sotro-Circle.mp4" "$SOTRO_WORK/Sotro-Circle-web.mp4"
```

The scripts read the existing Bell mesh and horizon from `../../site/assets/` and write the movies to the temporary directory. To check the committed movies after compiling the renderer, run `python3 source/check.py Sotro-Circle.mp4 Sotro-Circle-web.mp4`. This checks the rotation direction, stroke placement, circle boundary and visibility of all 72 rays at both sizes.

To regenerate the static artwork with Inkscape, run the following commands in this directory.

```sh
python3 source/mark.py
inkscape Sotro-Circle.svg --export-width=2048 --export-filename=Sotro-Circle.png
```
