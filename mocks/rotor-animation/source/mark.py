"""Read the supplied Radial Logo Generator artwork, preserving its two tapered paths per ray."""
from pathlib import Path
from math import atan2, degrees, hypot
from dataclasses import dataclass
from xml.etree import ElementTree as ET
import json

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT.parent / 'assets/radial-logo-bundle'
CONFIG = json.loads((BUNDLE/'config.json').read_text())
SVG = (BUNDLE/'radial-logo.svg').read_text()
COUNT = CONFIG['count']
SPACING = 360 / COUNT
START = CONFIG['rotation']
BLADES = 4
PER_BLADE = COUNT // BLADES
ARC = SPACING * (PER_BLADE-1)
INK = tuple(bytes.fromhex(CONFIG['fg'][1:]))
assert COUNT == 72 and CONFIG['mode'] == 'segments' and CONFIG['cap'] == 'round'

@dataclass(frozen=True)
class Stroke:
    # Values normalized by the canvas diameter, including the start inset.
    start: float
    end: float
    root: float
    tip: float

def read_strokes():
    svg = ET.fromstring(SVG)
    width = float(svg.get('width'))
    assert width == float(svg.get('height'))
    def point(circle):
        x,y = (float(circle.get(key))/width-.5 for key in ['cx','cy'])
        return hypot(x,y),float(circle.get('r'))/width,degrees(atan2(y,x))
    group=svg.find('{*}g')
    assert group.get('fill') == CONFIG['fg']
    points=group.findall('{*}circle')
    assert len(points)==COUNT*4
    rays=[]
    for j in range(COUNT):
        pair=[]
        for index in [4*j,4*j+2]:
            a,r,_=point(points[index])
            b,s,angle=point(points[index+1])
            assert abs((angle-(START+j*SPACING)+180)%360-180)<.003  # Endpoint coordinates are rounded to 0.01 px.
            pair.append(Stroke(a,b,r,s))
        rays.append(tuple(pair))
    return rays

RAYS=read_strokes()

def circular_svg():
    # Keep every original polygon and round cap intact. Only the square paper
    # background is removed, and the existing paths are clipped to the disc.
    shape = SVG[SVG.index('<g '):SVG.index('</g>')+4]
    return (SVG[:SVG.index('<rect ')] +
            '<defs><clipPath id="disc"><circle cx="1024" cy="1024" r="1024"/></clipPath></defs>\n'
            '<g clip-path="url(#disc)">\n' + shape + '\n</g>\n</svg>\n')

if __name__ == '__main__':
    target=ROOT/'Sotro-Circle.svg'
    target.write_text(circular_svg())
    print(f'{COUNT} rays · {SPACING}° intervals · {START}° origin · {target.name}')
