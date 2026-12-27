"""Local post-hoc diagnostic for ge-041. No image-model calls, no score changes."""
import json
import math
import os
import re

from playwright.sync_api import sync_playwright

from sketches import ROOT, make, backend


def flat_clock(x, y, r, angle, color):
    """Draw the same clock in absolute coordinates, including both rotated hands."""
    t = math.radians(angle)
    dx, dy = math.cos(t), math.sin(t)
    points = (f"{x+r*.71*dy} {y-r*.71*dx}L{x} {y}"
              f"L{x+r*.49*dx} {y+r*.49*dy}")
    return (f'<g><circle cx="{x}" cy="{y}" r="{r}" fill="#fffdf3" stroke="{color}" stroke-width="15"/>'
            f'<path d="M{points}" stroke="#2f2b23" stroke-width="9" stroke-linecap="round" fill="none"/>'
            f'<circle cx="{x}" cy="{y}" r="8" fill="{color}"/></g>')


def flatten(svg, centers=None):
    raw = re.findall(r'<g transform="translate\((\d+) (\d+)\)">\s*<circle r="(\d+)"'
                     r'.*?stroke="(#[\da-f]+)".*?rotate\((-?\d+)\).*?</g>', svg, re.S)
    if len(raw) != 3:
        raise ValueError("Expected three clock groups")
    faces = []
    for i, (x, y, r, color, a) in enumerate(raw):
        x, y, r = centers[i] if centers else (int(x), int(y), int(r))
        faces.append(flat_clock(x, y, r, int(a), color))
    return svg[:svg.index("<g ")] + "".join(faces) + svg[svg.rindex("</g>")+4:]


def run(dest):
    backend.check_upstream()
    from cc_genclaw.tools._code_scene_draft.generate import _clamp_svg_to_canvas
    from cc_genclaw.tools._code_scene_draft.render import _wrap_svg_in_html

    dest.mkdir(parents=True, exist_ok=True)
    original = next(svg for key, svg, _ in make() if key == "ge-041")
    variants = {"input": original,
                "upstream": _clamp_svg_to_canvas(original),
                "flat": _clamp_svg_to_canvas(flatten(original)),
                "margin": _clamp_svg_to_canvas(flatten(original, [(132,215,100),
                                                            (379,228,100), (260,520,108)]))}
    records = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("GC_CHANNEL") or None, args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 1024, "height": 768})
        page.route("**/*", lambda route: route.abort())
        for name, svg in variants.items():
            # Only use this repository's known static drawing, never arbitrary external code.
            page.set_content(_wrap_svg_in_html(svg))
            measured = page.evaluate("""() => {
                const svg = document.querySelector('svg');
                const clocks = [...svg.querySelectorAll('g > circle:first-child')];
                return {viewBox: svg.getAttribute('viewBox'), clocks: clocks.map(c => {
                    const box = c.getBoundingClientRect();
                    const stroke = parseFloat(c.getAttribute('stroke-width')) * c.getScreenCTM().a;
                    return {cx: box.x + box.width/2, right: box.right + stroke/2};
                })};
            }""")
            clocks = measured["clocks"]
            if len(clocks) != 3:
                raise ValueError("Missing clock")
            measured["left_centers"] = sum(c["cx"] < 512 for c in clocks)
            measured["left_discs"] = sum(c["right"] <= 512 for c in clocks)
            records[name] = measured
            page.screenshot(path=dest / (name+".png"))
            (dest / (name+".svg")).write_text(svg, encoding="utf8")
        browser.close()
    (dest / "geometry.json").write_text(json.dumps(records, indent=2), encoding="utf8")
    print(json.dumps(records, indent=2))
    return records


if __name__ == "__main__":
    run(ROOT / "runs/geometry")
