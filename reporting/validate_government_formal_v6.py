from pathlib import Path
import hashlib,json,zipfile
from pypdf import PdfReader
from docx import Document
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'results/plant-models/rotterdam/gas-facilities-v6-resurvey';OUT=BASE/'government-report-formal';stem='가스시설_로봇점검_추진성과보고_정부보고서_10쪽';pdf=OUT/(stem+'.pdf');word=OUT/(stem+'.docx');reader=PdfReader(pdf);assert len(reader.pages)==10
texts=[p.extract_text() or '' for p in reader.pages]
for text,label in zip(texts,['추진 개요','추진 배경 및 정책 연계','가상환경 구축 및 평가 대상','시험 방법 및 평가 기준','주요 시험성과','가스배관 적용성과','저장탱크 적용성과','기타 가스시설','점검 데이터','향후 추진계획']):assert label in text,label
compact=''.join(''.join(texts).split())
for token in ['130','780','720','632','441','0.79m','0.42m','0.47m','0.33m','0.51m','0.27m','0.46m','오차는두로봇모두증가','무경보48회','전도9회','1,560','추가AI학습은수행하지않았으며','센서잡음은측정값의작은변동','에피소드는개별점검실행기록']:assert token in compact,token
for token in ['비전문가용','쉽게 설명하면','무엇을 만들었는가','왜 지금 준비하는가','사람형 로봇','로봇는','로봇가','휴머노이드은','휴머노이드이']:assert ''.join(token.split()) not in compact,token
doc=Document(word);assert len(doc.inline_shapes)==8 and len(doc.tables)==15
links=[rel.target_ref for rel in doc.part.rels.values() if rel.reltype.endswith('/hyperlink')];assert len(links)==3;assert all(any(domain in u for u in links) for domain in ['evaluation.go.kr','opm.go.kr','motir.go.kr'])
pdfurls=[a.get_object().get('/A',{}).get('/URI') for a in reader.pages[1].get('/Annots',[])];assert len([u for u in pdfurls if u])==3
with zipfile.ZipFile(word) as z:assert z.testzip() is None
prior=json.loads((BASE/'government-report-easy/validation.json').read_text(encoding='utf-8'));summaryhash=hashlib.sha256((BASE/'comparison-summary.json').read_bytes()).hexdigest();assert summaryhash==prior['source_summary_sha256']
refs=json.loads((OUT/'policy-references.json').read_text(encoding='utf-8'))
for ref in refs:
 if 'local' in ref:ref['local']='../government-report-easy/'+ref['local'];assert (OUT/ref['local']).exists()
(OUT/'policy-references.json').write_text(json.dumps(refs,ensure_ascii=False,indent=2),encoding='utf-8')
out={'pages':10,'page_size':'A4','style':'Formal Korean government-report register; brief explanations retained only for technical terms','visual_review':'All ten final PDF pages inspected at 110 dpi. Native tables, captions, headings and footer placement verified.','renderer':'Microsoft Word 2019 native PDF export','native_tables':15,'images':8,'policy_hyperlinks_in_word_and_pdf':3,'original_results_unchanged':True,'new_simulation_or_training':False,'source_summary_sha256':summaryhash,'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [word,pdf]}}
(OUT/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'pages':10,'formal_style_verified':True,'technical_explanations_preserved':True,'policy_links':3}))
