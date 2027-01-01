"""Write an offline HTML view of archived results and attributed saved renders."""
import base64
from html import escape
from pathlib import Path
from .analysis import FACILITIES, summarize_trials
from .archive import archive_root, load_trials


def write_report(output, *, root=None):
    """Create a self-contained HTML file, refusing to replace an existing output.

    Shows archived data and saved poses; no physics, training or external web
    request is performed. Unitree's complete notice accompanies robot renders.
    """
    base = archive_root(root)
    summary = summarize_trials(load_trials(root=base))
    output = Path(output)
    if output.exists():
        raise FileExistsError('Refusing to overwrite an existing report')
    if output.resolve().is_relative_to(base / 'data'):
        raise ValueError('Write reports outside the reviewed input data')
    def image(name):
        data = base64.b64encode((base / 'docs/images' / name).read_bytes()).decode('ascii')
        return f'<img alt="{escape(name)}" src="data:image/png;base64,{data}">'
    blocks = []
    for facility in FACILITIES:
        rows = [r for r in summary['by_facility_robot'] if r['facility'] == facility]
        table = ''.join(f'<tr><td>{r["robot"]}</td><td>{r["fixed_endpoint_error_m"]:.3f}</td><td>{r["adaptive_endpoint_error_m"]:.3f}</td><td>{r["fixed_at_adaptive_end_error_m"]:.3f}</td></tr>' for r in rows)
        blocks.append(f'<section><h2>{escape(facility)}</h2>{image(facility+"-facility.png")}<table><tr><th>Robot</th><th>Fixed endpoint (m)</th><th>Adaptive endpoint (m)</th><th>Fixed at adaptive end (m)</th></tr>{table}</table><div class="pair">{image(facility+"_go2_final.png")}{image(facility+"_g1_final.png")}</div></section>')
    notice = escape((base / 'LICENSES/Unitree-BSD-3-Clause.txt').read_text(encoding='utf-8-sig'))
    html = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Gas facility inspection — archived study</title>'
    html += '<style>body{max-width:1100px;margin:2em auto;padding:0 1em;font:16px system-ui;color:#183034}h1,h2{color:#164d48}section{margin:3em 0;border-top:1px solid #bbb;padding-top:1em}img{width:100%;height:auto}.pair{display:grid;grid-template-columns:1fr 1fr;gap:1em}table{border-collapse:collapse;width:100%;margin:1em 0}td,th{text-align:left;padding:.6em;border-bottom:1px solid #bbb}pre{white-space:pre-wrap}@media(max-width:650px){.pair{grid-template-columns:1fr}}</style>'
    html += f'<h1>Gas Facility Robot Inspection</h1><p>Archived synthetic v6 study — Ugwiyeon Lee (lyullee).</p><p>{summary["paired_comparisons"]} paired comparisons; 720 leak pairs; 60 non-leak pairs. Initial fused detection: 224/240 majority conditions in both methods. Procedure complete: 632/720; verified 3D proximity: 441/720.</p><p>This page displays saved results and predetermined scenario 01 / SE wind / seed17 poses. No new physics or training runs. Observation-vantage arrival is different from true-source proximity. Pipeline localization worsens for both robots.</p>'
    html += ''.join(blocks)
    html += '<footer><h2>Scope and attribution</h2><p>Original report contributions and synthetic data: Ugwiyeon Lee / lyullee, CC BY 4.0. Robot appearance: Unitree Robotics, BSD-3-Clause. No vendor endorsement. Research only; not field validation or a certified safety distance.</p><p><a href="https://github.com/lyullee/gas-facility-robot-sim">Source and full notices</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p><details><summary>Unitree license and disclaimer</summary><pre>'+notice+'</pre></details></footer></html>'
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as f:
        f.write(html)
    return output.resolve()
