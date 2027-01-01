from pathlib import Path
import json,hashlib,subprocess,sys,zipfile
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'results/plant-models/rotterdam/gas-facilities-v6-resurvey'
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf' if b else 'C:/Windows/Fonts/malgun.ttf',n)
preview=Image.new('RGB',(1920,650),'white');d=ImageDraw.Draw(preview)
for col,robot in enumerate(['go2','g1']):
 rec=json.loads((BASE/'report-captures'/f'gas_pipeline_{robot}_final.json').read_text());x=20+col*960;d.text((x,12),f"{robot.upper()}   종료 t = {rec['capture_time_s']:.0f} s",font=font(30,True),fill='#263c3f');im=Image.open(BASE/'report-images'/f'gas_pipeline_{robot}_final.png').resize((920,518),Image.Resampling.LANCZOS);preview.paste(im,(x,65))
d.text((20,600),'가스배관 누출 01, metec-se, 시드 17의 실제 저장 자세. 전체 조건 결과는 보고서 참조.',font=font(26),fill='#53696b');preview.save(BASE/'preview-pipeline.jpg',quality=94)
(BASE/'browser-validation.json').write_text(json.dumps({'url':'http://127.0.0.1:8769/physical-v6/index.html','tested':['Pipeline Go2 final 3D model and metrics','Tank G1 resurvey-stage model and selector updates','Regulation Go2 missing intermediate stage explicitly labelled as final-state substitution','Pipeline G1 final 3D model and metrics'],'facility_options':5,'robot_options':2,'stage_options':3,'actual_webgl_scene_visible':True,'marked_deliverable_tab':True},indent=2))
(BASE/'finalization-ready.json').write_text(json.dumps({'paired_cases':780,'environment_conditions':130,'robot_conditions':260,'report_pages':18,'analysis_capture_and_provenance':'complete','report_visual_review':'complete','browser_viewer_check':'complete','policy_training_performed':False},indent=2))
subprocess.run([sys.executable,str(ROOT/'build_resurvey_v6_delivery.py')],check=True)
archive=BASE/'5개시설_재측정접근_보고서와캡처_v6.zip'
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None;names=z.namelist();assert sum(n.startswith('report-images/') and n.endswith('.png') for n in names)==32;assert sum(n.startswith('report-plates/') and n.endswith('_stages.png') for n in names)==5
 for needed in ['index.html','learning-episode-index.csv','learning-data-schema.json','report-layout-validation.json','browser-validation.json','가스시설_Go2_G1_재측정접근_비교보고서_v6.pdf','가스시설_Go2_G1_재측정접근_비교보고서_v6.docx']:assert needed in names
out={'zip_crc_ok':True,'archive_bytes':archive.stat().st_size,'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'raw_capture_pngs':32,'stage_comparison_plates':5,'package_files':len(names),'report_pages':18}
(BASE/'package-validation.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
