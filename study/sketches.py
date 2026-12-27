"""Readable SVG plans produced from the seven public instructions for this run.

Codex supplies the SVG/legend. GenClaw parses and executes them via draft_scene.
No image output or benchmark evaluation metadata are used by the drawing functions.
"""
import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import backend


def doc(body, w=1024, h=768, bg="#f7f2e9"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<rect width="{w}" height="{h}" fill="{bg}"/>{body}</svg>')


def clock(x, y, r, angle, color):
    return f"""<g transform="translate({x} {y})">
    <circle r="{r}" fill="#fffdf3" stroke="{color}" stroke-width="15"/>
    <path d="M0 -{r*.71}L0 0L{r*.49} 0" stroke="#2f2b23" stroke-width="9" stroke-linecap="round" fill="none" transform="rotate({angle})"/>
    <circle r="8" fill="{color}"/></g>"""


def spoon(x, y, angle, color, scale=1):
    return f"""<g transform="translate({x} {y}) rotate({angle}) scale({scale})">
    <ellipse rx="71" ry="102" cy="-121" fill="{color}"/>
    <rect x="-18" y="-36" width="36" height="270" rx="18" fill="{color}"/>
    <path d="M-33 -173Q-69 -111 -29 -70" stroke="white" stroke-width="6" fill="none"/></g>"""


def make():
    vehicles = """<rect width="1024" height="335" fill="#d3e5ee"/>
    <rect y="335" width="1024" height="433" fill="#c2c1b9"/>
    <rect x="25" y="146" width="516" height="250" rx="26" fill="#8c4925"/>
    <path d="M52 195H506V274H52Z" fill="#c3d8dc" stroke="#59341f" stroke-width="9"/>
    <path d="M120 195V274 M191 195V274 M262 195V274 M333 195V274 M404 195V274" stroke="#713819" stroke-width="11"/>
    <path d="M589 133H850V195H947L995 311V397H589Z" fill="#158640"/>
    <path d="M870 218H932L965 293H870Z" fill="#c3d8dc"/>
    <path d="M850 175V392" stroke="#0c5e18" stroke-width="9"/>"""
    for x in (113,457,659,930):
        vehicles += f'<circle cx="{x}" cy="396" r="43" fill="#25292b"/><circle cx="{x}" cy="396" r="19" fill="#999"/>'
    vehicles += """<g transform="translate(505 586) rotate(-9)">
    <rect x="-231" y="-32" width="462" height="78" rx="36" fill="#f21e22"/>
    <circle cx="-149" cy="56" r="25" fill="#27282b"/><circle cx="149" cy="56" r="25" fill="#27282b"/></g>"""
    yield "ge-001", doc(vehicles), "A brown bus parked beside a green truck, with a single clearly red skateboard close to the camera in the foreground."
    faces = clock(179,195,130,29,"#506577")+clock(480,218,130,86,"#762e23")+clock(303,523,138,-40,"#393839")
    cat = """<path d="M824 620Q980 695 968 517" stroke="#cb773a" stroke-width="46" stroke-linecap="round" fill="none"/>
    <ellipse cx="797" cy="497" rx="126" ry="193" fill="#c77337"/>
    <path d="M673 179L744 223Q794 206 850 223L918 179L904 308Q907 395 797 407Q681 391 684 308Z" fill="#e58d4c"/>
    <path d="M727 296L755 310M867 296L839 310M783 337H807L795 349Z" stroke="#3b251d" stroke-width="10"/>"""
    yield "ge-041", doc(faces+cat), "Three separate wall clocks grouped to the left, one real cat sitting to their right."
    sofa = """<rect x="467" y="192" width="517" height="305" rx="57" fill="#bc151c"/>
    <rect x="450" y="407" width="540" height="163" rx="32" fill="#e21f2b"/>
    <path d="M468 378V533H978V378M720 211V481" stroke="#ad141c" stroke-width="16" fill="none"/>"""
    surface = """<path d="M0 510L361 470L456 768H0Z" fill="#c1996c"/>"""
    yield "ge-081", doc(sofa+surface+spoon(200,480,-15,"#135ed9")), "A clearly blue spoon close to the camera on the left on a tabletop, and a red couch on the right in the same room."
    boats = '<rect width="1024" y="147" height="421" fill="#4b99bc"/>'
    for x, y in [(179,212),(512,248),(839,203)]:
        boats += f"""<g transform="translate({x} {y})"><path fill="white" d="M-135 12H137L81 83H-90Z M-83 8L-49 -57H42L97 8Z"/>
        <path fill="#567384" d="M-52 -4L-37 -43H29L55 -4Z"/></g>"""
    boats += """<path d="M0 488H1024V768H0Z" fill="#d3aa83"/>
    <ellipse cx="511" cy="600" rx="388" ry="142" fill="#fff"/>
    <g transform="translate(503 586) rotate(-9)">
    <rect x="-269" y="-86" width="538" height="169" rx="80" fill="#92c93c"/>
    <rect x="-287" y="-35" width="574" height="75" rx="37" fill="#16873c"/>
    <path d="M-214 0L-163 -18L-117 18L-67 -18L-17 18L34 -18L82 18L130 -18L177 16L224 -8" fill="none" stroke="#efbd2e" stroke-width="10"/></g>"""
    yield "ge-121", doc(boats,bg="#b1dcf5"), "Three separate white boats on the water behind one green hot dog on the waterfront table. Make the frankfurter and bun unmistakably green."
    rackets=""
    for x, angle, c in [(151,-10,"#b0472a"),(414,10,"#256695")]:
        rackets+=f"""<g transform="translate({x} 200) rotate({angle})"><ellipse rx="102" ry="143" fill="#d5e2db" stroke="{c}" stroke-width="16"/>
        <path d="M-50 125L0 220L50 125M0 220V370" fill="none" stroke="{c}" stroke-width="17"/>
        <path d="M0 233V370" stroke="#25282e" stroke-width="33"/></g>"""
    for x,y in [(761,172),(882,477)]:
        rackets+=f"""<g transform="translate({x} {y})"><path d="M-62 -10L-28 104H28L65 -10Z" fill="#81b13b"/>
        <path d="M-85 13C-156 -23 -87 -107 -48 -80Q-10 -153 58 -74Q136 -81 112 -2Q73 44 7 27Q-49 59 -85 13Z" fill="#258342"/></g>"""
    for x,y in [(159,667),(444,672),(685,650)]:
        rackets+=f'<circle cx="{x}" cy="{y}" r="69" fill="#d2df28" stroke="#a5b823" stroke-width="4"/>'
    yield "ge-161",doc(rackets,bg="#dec3a2"),"A realistic overhead flat lay with two tennis rackets, two whole heads of broccoli and three tennis balls."
    bench="""<path d="M194 141V404M833 141V404" stroke="#343c3b" stroke-width="42"/>
    <path d="M114 67H910V135H114Z M114 157H910V226H114Z M132 247H892L935 319H89Z" fill="#975326"/>
    <rect x="89" y="319" width="846" height="29" fill="#6b3d21"/>"""
    yield "ge-201",doc(bench+spoon(492,589,72,"#9aa9b7",.57),bg="#e9dfcf"),"One much larger park bench taking up the upper half of the image, a clearly smaller metal spoon on the ground below it in the lower part of the frame."
    clocks = "".join(clock(x,y,129,a,c) for x,y,a,c in [
        (173,190,13,"#91432f"),(512,190,-53,"#346d77"),(848,190,120,"#373436"),
        (173,560,195,"#535d48"),(512,560,99,"#344560"),(848,560,-155,"#865c37")])
    yield "ge-241",doc(clocks),"Six individual real clocks mounted on a single wall in two rows of three, visible together in one photograph."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=ROOT / "runs/redraw/guided",
                        help="Folder for the sketch directory and generation prompt JSONs")
    args = parser.parse_args()
    backend.check_upstream()
    from cc_genclaw.tools._code_scene_draft import core
    from cc_genclaw.tools._code_scene_draft import generate as G
    prompts = {c["id"]: c["prompt"] for c in json.loads((ROOT/"runs/mini/manifest.json").read_text(encoding="utf8"))["cases"]}
    base = args.dest / "sketch"
    for key, svg, layout in make():
        raw = json.dumps({"high_level_description":layout}, ensure_ascii=False) + "\n===SVG_CODE_START===\n" + svg
        # The code above is the explicit Codex implementation of the drafting model's response.
        # Run the published parser, draft archive and browser renderer on it.
        with patch.object(G, "generate", return_value=G._parse_response(raw)):
            result = core.draft_scene(prompts[key], str(base/key), self_review=False)
        if result["status"] != "success":
            raise RuntimeError(result["error"])
        record = dict(id=key, arm="guided", source=None, route="code_scene_draft+i2i",
                      prompt=prompts[key]+"\nUse the attached sketch as a layout guide. "+layout+
                      " Create one coherent natural photograph with real objects, materials and lighting, without illustration styling.",
                      plan=layout, sketch=f"sketch/{key}/step2_draft.png")
        (base.parent/(key+".json")).write_text(json.dumps(record, indent=2), encoding="utf8")
        print(key, flush=True)
