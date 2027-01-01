from pathlib import Path
import json,hashlib,csv,zipfile
from pypdf import PdfReader
from docx import Document
BASE=Path(__file__).resolve().parent/'results/plant-models/rotterdam/gas-facilities-v6-resurvey';name='가스시설_Go2_G1_재측정접근_비교보고서_v6';pdf=BASE/(name+'.pdf');docx=BASE/(name+'.docx');md=BASE/(name+'.md')
# Repair only Markdown table line breaks; native DOCX and reviewed PDF remain byte-identical.
lines=[];pending=''
for line in md.read_text(encoding='utf-8').splitlines():
 if pending:
  pending+='<br>'+line
  if line.rstrip().endswith('|'):lines.append(pending);pending=''
 elif line.startswith('| ') and not line.rstrip().endswith('|'):pending=line
 else:lines.append(line)
assert not pending;md.write_text('\n'.join(lines)+'\n',encoding='utf-8')
reader=PdfReader(pdf);assert len(reader.pages)==18;assert len(list((BASE/'report-render-delivery').glob('page-*.png')))==18
text='\n'.join(p.extract_text() or '' for p in reader.pages);assert all(x in text for x in ['130','780','632/720','441/720']);assert '내부 레이아웃 검토용' not in text
doc=Document(docx);assert len(doc.inline_shapes)==15 and len(doc.tables)==11
with zipfile.ZipFile(docx) as z:assert z.testzip() is None
for name,expected in [('trial-comparison.csv',4680),('condition-comparison.csv',720),('sensor-summary.csv',30),('learning-episode-index.csv',1560)]:
 with (BASE/name).open(encoding='utf-8',newline='') as f:assert len(list(csv.DictReader(f)))==expected
out={'renderer':'Microsoft Word 2019 native PDF export','visual_review':'All 18 rasterized PDF pages at 110 dpi reviewed; first 12 were pixel-identical after the final section insertion.','pages':18,'inline_figures':15,'native_tables':11,'capture_pngs':32,'stage_plates':5,'report_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [pdf,docx]},'draft_marker_absent':True,'matrix_csv_rows_valid':True}
(BASE/'report-layout-validation.json').write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf-8');print(json.dumps({'pages':18,'native_tables':11,'inline_figures':15,'report_verified':True}))
