"""Native Korean report from paired physical alarm/resurvey/approach runs."""
from pathlib import Path
from collections import Counter
import json,math,sys
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'results/plant-models/rotterdam/gas-facilities-v6-resurvey';V5=BASE.with_name('gas-facilities-v5')
LABEL={'gas_pipeline':'가스배관','regulation_metering':'정압·계량','tank_storage':'저장탱크','compression_station':'압축기','vaporizer_supply':'기화·공급'}
STATUS={'approach_station_confirmed':'관측 위치 도착·확인','budget_complete':'240초 예산 종료','body_collision':'몸체 접촉 중단','fell':'전도','stalled':'정체','no_resurvey_route':'재측정 경로 없음','no_approach_route':'접근 경로 없음','no_alarm_budget_complete':'무경보 종료'}
S=json.loads((BASE/'comparison-summary.json').read_text());R=json.loads((BASE/'paired-results-enriched.json').read_text());G=[r for r in S['summary'] if r['channel']=='fused'];POS=[r for r in R if r['source_id']]
DRAFT='--draft' in sys.argv
assert (DRAFT or S['paired_cases']==780) and len(G)==10,'Full benchmark required'
def val(x):return '—' if x is None else f'{x:.2f}'
def mean(v):
 v=[x for x in v if x is not None and math.isfinite(x)]
 return sum(v)/len(v) if v else None
doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11);sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
for name in ['Normal','Title','Heading 1','Heading 2','Caption','Footer']:
 st=doc.styles[name];st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0);st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Malgun Gothic');st.font.size=Pt(18 if name=='Title' else 15 if name=='Heading 1' else 12);st.paragraph_format.line_spacing=1.1;st.paragraph_format.space_after=Pt(6)
doc.styles['Caption'].font.size=Pt(10);doc.styles['Caption'].font.bold=False;doc.styles['Caption'].paragraph_format.keep_with_next=False
for b in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):b.set(qn('w:val'),'nil')
foot=sec.footer.paragraphs[0];foot.add_run('가스시설 경보 후 재측정·접근 비교 v6   ');field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
md=[]
def p(s):doc.add_paragraph(s);md.extend([s,''])
def h(s,page=False):
 x=doc.add_heading(s,1)
 if page:x.paragraph_format.page_break_before=True;x.paragraph_format.space_before=Pt(0)
 md.extend(['## '+s,''])
def table(headers,rows,widths):
 t=doc.add_table(rows=1,cols=len(headers));t.autofit=False
 for c,w in zip(t.columns,widths):c.width=Inches(w)
 for c,s in zip(t.rows[0].cells,headers):c.text=str(s)
 repeat=OxmlElement('w:tblHeader');repeat.set(qn('w:val'),'true');t.rows[0]._tr.get_or_add_trPr().append(repeat)
 for row in rows:
  for c,s in zip(t.add_row().cells,row):c.text=str(s)
 for i,row in enumerate(t.rows):
  no=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(no)
  for c,w in zip(row.cells,widths):
   c.width=Inches(w);pr=c._tc.get_or_add_tcPr();b=OxmlElement('w:tcBorders')
   for side in ['top','bottom','left','right']:
    e=OxmlElement('w:'+side);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');b.append(e)
   pr.append(b)
   if i==0:sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8ECED');pr.append(sh)
   for par in c.paragraphs:
    par.paragraph_format.space_after=Pt(3);par.paragraph_format.space_before=Pt(3)
    if i==0:par.paragraph_format.keep_with_next=True
    for run in par.runs:run.font.size=Pt(10)
 md.extend(['| '+' | '.join(str(x).replace('\n','<br>') for x in headers)+' |','| '+' | '.join(['---']*len(headers))+' |']);md.extend('| '+' | '.join(str(x).replace('\n','<br>') for x in row)+' |' for row in rows);md.append('')
def pic(path,caption,width=5.85):
 x=doc.add_paragraph();x.alignment=1;x.paragraph_format.keep_with_next=True;x.add_run().add_picture(str(path),width=Inches(width));doc.add_paragraph(caption,'Caption');md.extend([f'![{caption}]({path.relative_to(BASE).as_posix()})',''])
doc.add_heading('가스시설 경보 후 재측정·접근 비교',0);md.extend(['# 가스시설 경보 후 재측정·접근 비교',''])
if DRAFT:p(f"내부 레이아웃 검토용 미완료 초안. 현재 {S['paired_cases']}/780쌍 집계. 완료 결과로 인용하지 않음.")
total=sum(r['fixed_detected'] for r in G)
p(f"가스배관을 중심으로 정압·계량, 저장탱크, 압축기, 기화·공급의 5개 상세 시설에서 Go2와 G1의 경보 후 재측정·접근을 물리적으로 실행했다. 대표 누출 12곳, 두 바람, 메탄 30 g/h를 유지했다. 양성 720쌍과 무누출 60쌍을 고정 순찰과 비교했다. 밀집 플랜트는 제외했다.")
p('대외 보고의 가상조건 수는 누출 120종과 비누출 10종을 합한 130종이다. 로봇을 구분하면 260개 로봇별 조건이고, 잡음 세 번을 반복하면 780쌍의 방식 비교가 된다. 시설·바람·누출 설정 수와 로봇 수, 반복 수를 분리해 집계한다.')
p(f"어느 센서든 검지한 조건은 두 방식 모두 {total}/240조건이었다. 경보 전 경로가 같으므로 이 검지율 일치는 설계상 예상된 결과다. 경보 이후 3곳 재측정과 관측 위치 도착·5초 확인은 {S['confirmed_approaches']}/720회, 그중 최종 센서가 실제 누출원과 3차원 거리 1.5 m 이내인 경우는 {S['verified_3d_approaches']}/720회였다. 이 두 수치를 구분해야 한다.")
ef=mean([r['fixed']['sensors']['fused']['location_error_m'] for r in POS if r['fixed']['sensors']['fused']['detected']]);ea=mean([r['adaptive']['sensors']['fused']['location_error_m'] for r in POS if r['adaptive']['sensors']['fused']['detected']]);ec=mean([r['fixed']['fused_error_at_adaptive_end_m'] for r in POS if r['fixed']['sensors']['fused']['detected']])
p(f"양성 잡음 반복의 검지된 시험에서 융합 위치 오차 평균은 고정 순찰 종료 {val(ef)} m, 재측정 방식 종료 {val(ea)} m였다. 재측정 방식과 같은 경과 시간에서 고정 순찰의 평균은 {val(ec)} m였다. 종료 시점 오차와 같은 시각 오차를 함께 보고, 재측정이 항상 개선된다고 해석하지 않는다.")
p('주 대상인 가스배관에서는 평균 오차가 Go2 '+val(G[0]['fixed_error_m'])+' → '+val(G[0]['adaptive_error_m'])+' m, G1 '+val(G[1]['fixed_error_m'])+' → '+val(G[1]['adaptive_error_m'])+' m로 악화했다. 배관의 관측 위치 확인은 두 로봇 모두 72/72회였지만, 접근 동작 완료와 위치 추정 개선은 같은 성과가 아니다. 배관 적용 전 재측정 지점·정보량·종료 판단의 보완이 필요하다.')
p('이 결과는 시설·정책·센서 가정을 고정한 도입 전 가상 시험이다. 아래의 접근 실패, 높은 누출원의 관측 한계와 모델 단순화를 포함해 검토해야 한다. 1 m 목표 이격과 1.5 m 평가지표는 이 실험의 설계값이며 현장 가스 작업의 안전거리 기준이 아니다.')

h('1. 시험 조건과 재현 구조')
table(['항목','이번 시험 조건'],[
 ['조합','5시설 × 2로봇 × 12누출 × 2바람 × 3잡음 = 양성 720쌍. 무누출 60쌍 추가'],
 ['시설·물리','v5의 상세 부품 충돌 고체, 연속 슬래브 접촉, 동일 가스 체적 격자와 바람장 유지'],
 ['이동 제어','로봇별 기존 공개 ONNX 정책을 두 방식에서 동일하게 유지, 명령 속도 0.25 m/s. 추가 신경망 훈련 없음'],
 ['바람','metec-se (0.7396, −0.3259), metec-nw (−0.8675, 1.0693) m/s'],
 ['가스','단일 메탄 누출 30 g/h, GADEN 60초 예열, 가스 적분 0.1초'],
 ['센서','1 Hz 측정, 레이저 8방향/초. 배경 대비 증가분 기준 점 0.55 ppm 연속 2회, 레이저 5 ppm·m 경보'],
 ['응답·잡음','점 시정수 1초, 표준편차 0.05 ppm. 레이저 0.3 ppm·m. 잡음 시드 17/43/89'],
 ['동일 예산','두 방식 모두 최대 240초. 고정 순찰은 경로 완료 후 마지막 위치에서 측정 지속'],
 ['조기 종료','재측정 방식은 3지점 방문·접근·5초 확인, 또는 접촉·전도·정체 시 종료'],
 ['물리 중단','비발 부위의 4 mm 초과 관통 접촉, 기존 높이·자세 전도 기준. 이동 중 5초 간격 진척 0.06 m 미만이 3회면 정체 중단'],
 ['방향·역추정','고정: 후보 순환 8방향. 경보 후: 상위 후보 4방향+순환 4방향. 동일 977후보, 비음수 방출 강도 Gaussian 적합'],
 ],[1.1,5.4])
p(f"시설·로봇별 고정 순찰의 전체 MuJoCo 상태와 이전 정책 출력을 1초마다 저장한 공유 물리 전개는 10개다. 첫 경보 시점에서 이를 복원하고 가스 시계를 맞춰 다시 전개한 물리 분기는 {S['physical_branches']}개다. 780쌍을 모두 서로 독립적인 초기 물리 시험으로 세지 않는다. 잡음 세 번은 동일 결정론적 가스장에 대한 센서 반복이며 독립적인 난류 반복도 아니다.")
p('기존 v5는 순찰 완료 시점에 센서 평가를 마쳤다. 이번 고정 대조군은 최대 240초 측정을 새로 계산했고 역추정 광선 적분 간격도 두 방식 모두 0.10 m로 맞췄다. 따라서 v5 보고서 수치와 이번 결과를 직접 차감하지 않는다. 센서 잡음은 같은 시드·채널·프레임 번호로 대응시켰고, 경보 이후 조준 방향 차이는 방식의 차이에 포함했다.')
p('metec-se와 metec-nw는 기존 조건 코드이며 위 벡터는 가상 좌표계에서의 이동 방향이다. 기상학적 의미에서 바람이 불어오는 방위와 구분한다.')
p('시험 환경은 Unitree 로봇 형상과 공개 정책을 사용하는 사용자 정의 MuJoCo 시험장에 GADEN 라이브러리를 연결한 구성이다. 다위치 측정의 후보 적합과 재측정 지점 선택은 이 프로젝트의 구현이며 ARMEx·Tri-Max 원문의 알고리즘과 실험을 그대로 재현·검증한 결과로 제시하지 않는다.')

h('2. 경보 후 재측정과 접근의 판정')
p('경보가 발생하면 현재 측정값으로 누출 후보 상위 4개를 계산한다. 지도에서 도달 가능한 자유 지점 중 후보 간 예측 측정값 차이가 큰 지점을 이동거리로 나눈 점수가 높은 곳을 고른다. 후보 평가는 결정론적 최대 64개 위치 표본을 사용한다. 각 지점에서 도착 후 3초 이상 측정하고 이를 3곳 반복한다. 실제 누출 좌표는 이 지점 선택과 경로 계획에 제공하지 않았다.')
p('이후 융합 추정 위치의 수평 약 1 m 주변에서 도달 가능한 관측 위치로 이동하고 5초 확인한다. 적합한 위치가 없으면 도달 가능한 가장 가까운 관측 위치를 고른다. 추정이 1 m 넘게 바뀌면 최소 5초 간격으로 최대 2회 재계획한다. 0.18 m 이내의 웨이포인트 도달, 기존 몸체·발 영역 통과 지도를 사용하며 실제 관절 물리 적분으로 이동한다.')
table(['지표','정의와 해석'],[
 ['검지 조건','누출·바람의 24조건 중 잡음 3회 과반 경보. 점·레이저·둘 중 하나인 융합을 별도 표시'],
 ['위치 오차','실제 표면 누출 좌표와 추정 후보 좌표의 3차원 거리. 미탐은 0으로 넣지 않음'],
 ['재측정 3곳','실제 로봇이 3개 측정 지점에 도착한 횟수. 접근 완료와 다름'],
 ['관측 위치 확인','재측정 3곳 이후 추정 관측 위치 도착과 5초 확인까지 완료'],
 ['엄격한 실제 접근','관측 위치 확인까지 완료했고 최종 센서가 실제 누출원 1.5 m 이내'],
 ['공통 근접 지표','첫 경보 이후 1 Hz 센서 위치 중 실제 누출원 1.5 m 이내가 한 번이라도 있음. 두 방식에 같은 정의 적용'],
 ],[1.3,5.2])
p('공통 근접 지표는 순찰 도중 우연히 가까이 지난 경우도 포함하므로 접근 임무 성공률로 부르지 않는다. 고정 순찰에는 의도적인 재측정·접근 단계가 없으므로 엄격한 접근 성공률의 대응값을 0%로 만들어 개선율을 주장하지 않는다. 또한 지상 로봇의 높은 벤트 관측 위치 도착은 상부 누출원까지 등반하거나 접촉했다는 뜻이 아니다.')

h('3. 검지율과 위치 추정 비교')
p('아래 검지는 시설·로봇당 24조건에서 잡음 3회의 과반 판정이다. 융합 오차는 양쪽 모두 검지한 동일 조건에서, 조건별 검지 반복의 평균을 다시 평균했다. 단위는 m다. 두 방식은 첫 경보까지 동일하므로 융합 검지수는 항상 같지만, 경로가 갈라진 뒤 점 센서나 레이저의 개별 검지수는 달라질 수 있다.')
table(['시설','로봇','융합 검지\n고정→재측정','고정 오차','재측정 오차','1 m 내 성공\n고정→재측정'],[[LABEL[r['facility']],r['robot'].upper(),f"{r['fixed_detected']}→{r['adaptive_detected']}/24",val(r['fixed_error_m']),val(r['adaptive_error_m']),f"{r['fixed_detected_and_located_within_1m']}→{r['adaptive_detected_and_located_within_1m']}/24"] for r in G],[1.1,.6,1.3,1.0,1.1,1.4])
p('1 m 내 성공은 검지와 3차원 위치 오차 1 m 이하를 동시에 만족한 반복이 잡음 3회 중 과반인 조건 수다. 미탐과 추정 실패를 성공으로 넣지 않았다.')
p('다음 표는 재측정 방식의 마지막 실제 측정 시각에 고정 순찰 데이터를 맞춘 비교다. 양쪽에서 검지한 같은 잡음 반복들의 평균이며, 실패 직전 측정이 없는 소수 제어 시각은 직전 측정 프레임으로 맞췄다. 양의 변화는 재측정 방식의 오차가 더 큰 경우다.')
table(['시설','로봇','고정 동일 시각(m)','재측정(m)','변화(m)'],[[LABEL[r['facility']],r['robot'].upper(),val(r['fixed_fused_error_at_adaptive_end_m']),val(r['adaptive_fused_error_at_end_m']),val(r['adaptive_fused_error_at_end_m']-r['fixed_fused_error_at_adaptive_end_m']) if r['adaptive_fused_error_at_end_m'] is not None and r['fixed_fused_error_at_adaptive_end_m'] is not None else '—'] for r in G],[1.2,.6,1.7,1.5,1.2])
rows=[]
for case in LABEL:
 for robot in ['go2','g1']:
  pp=next(r for r in S['summary'] if r['facility']==case and r['robot']==robot and r['channel']=='point');ll=next(r for r in S['summary'] if r['facility']==case and r['robot']==robot and r['channel']=='tdlas')
  rows.append([LABEL[case],robot.upper(),f"{pp['fixed_detected']}→{pp['adaptive_detected']}/24",f"{ll['fixed_detected']}→{ll['adaptive_detected']}/24"])
table(['시설','로봇','점 센서 검지','레이저 검지'],rows,[1.3,.8,2.1,2.1])
p(f"무누출 60쌍에서 융합 오경보는 고정 {S['false_alarms']['fixed']}건, 재측정 {S['false_alarms']['adaptive']}건이다. 이 지정 잡음·정상 바람 시험의 결과이며 현장 장기 오경보율 추정값이 아니다. 전체 개별 결과는 trial-comparison.csv와 condition-comparison.csv에 제공한다.")

h('4. 실제 재측정·접근과 물리 실패')
table(['시설','로봇','3곳 도착','관측 확인','실제 3D 접근'],[[LABEL[r['facility']],r['robot'].upper(),f"{r['resurvey3_trials']}/72",f"{r['approach_confirmed_trials']}/72",f"{r['verified_3d_trials']}/72"] for r in G],[1.3,.7,1.3,1.3,1.6])
p('위 표는 양성 잡음 반복 72회 기준이다. 미탐·시간 초과·경로 없음·물리 실패도 분모에 남겨 두었다. 같은 가스장의 잡음 반복이므로 72회를 독립적인 환경 표본으로 해석한 신뢰구간은 계산하지 않았다.')
p('실제 접근 거리 기준의 민감도는 전체 양성 720회에서 '+', '.join(f"{k} m 이내 {v}회" for k,v in S['approach_distance_sensitivity'].items())+'다. 모두 재측정 3곳·관측 위치 확인까지 완료한 뒤의 최종 센서 거리로 평가했으며, 주 지표는 사전에 정한 1.5 m 기준을 유지했다.')
table(['종료 상태','양성 시험 수'],[[STATUS.get(k,k),v] for k,v in S['adaptive_status_counts'].items()],[4.5,2.0])
table(['시설','로봇','고정 근접','재측정 근접','재측정 평균 시간(s)'],[[LABEL[r['facility']],r['robot'].upper(),f"{r['fixed_post_alarm_near_trials']}/72",f"{r['adaptive_post_alarm_near_trials']}/72",val(r['mean_adaptive_seconds'])] for r in G],[1.2,.6,1.3,1.3,1.9])
p('위의 근접은 경보 후 같은 1 Hz 관측 시각으로 평가했다. 시간은 미탐과 실패를 포함한 양성 시험 평균이다. 고정 방식은 최대 240초이며 순찰 후 제자리 측정을 포함한다. 이동거리 평균은 sensor-summary.csv에 함께 제공한다. 거리·시간의 절약은 조기 실패로도 발생할 수 있으므로 임무 성공과 함께 해석해야 한다.')

h('5. 대표 실패와 저장탱크 상부 벤트')
fail=[r for r in POS if r['seed']==17 and r['adaptive']['status'] in ['body_collision','fell','stalled','no_resurvey_route','no_approach_route']]
for r in fail[:4]:
 a=r['adaptive'];p(f"{LABEL[r['facility']]} {r['robot'].upper()}, {r['scenario']}, {r['wind']}: {a['sim_seconds']:.1f}초에 {STATUS.get(a['status'],a['status'])}. 재측정 지점 {a['resurvey_stations']}곳, 융합 오차 {val(a['sensors']['fused']['location_error_m'])} m. 이 실패는 완료로 보정하지 않았다.")
worse=[r for r in POS if r['seed']==17 and r['fixed']['sensors']['fused']['location_error_m'] is not None and r['adaptive']['sensors']['fused']['location_error_m'] is not None]
worse=sorted(worse,key=lambda r:r['adaptive']['sensors']['fused']['location_error_m']-r['fixed']['sensors']['fused']['location_error_m'],reverse=True)
for r in worse[:2]:
 f=r['fixed']['sensors']['fused']['location_error_m'];a=r['adaptive']['sensors']['fused']['location_error_m']
 if a>f:p(f"오차 악화 진단 사례: {LABEL[r['facility']]} {r['robot'].upper()}, {r['scenario']}, {r['wind']}, 시드17. 종료 오차는 고정 {f:.2f} m에서 재측정 {a:.2f} m가 됐다. 전체 집계 후 악화 폭으로 고른 진단 사례이며 대표 캡처 선정에는 쓰지 않았다.")
vents=[r for r in POS if r['facility']=='tank_storage' and r['scenario']=='03_vent_cap' and r['wind']=='metec-se' and r['seed']==17]
table(['로봇','상태','최종 실제 3D 거리(m)','융합 오차(m)'],[[r['robot'].upper(),STATUS.get(r['adaptive']['status'],r['adaptive']['status']),val(r['adaptive'].get('final_sensor_to_true_source_3d_m')),val(r['adaptive']['sensors']['fused']['location_error_m'])] for r in vents],[.6,2.3,1.9,1.5])
p('위 벤트의 표면 높이는 5.372 m다. 지상에서 조준할 수 있어도 센서 높이와 벤트 높이의 차이가 남는다. 엄격한 실제 접근이 실패하면 수평 관측 위치 도착과 구분한다. 이 시험은 지상 이동이며 탱크 사다리·계단 승강과 상부 작업은 검증하지 않았다.')

h('6. 검증 확인과 해석의 한계')
err=max(x for r in S['prefix_restore_checks'] for x in r['base_errors_m']);p(f"10개 공유 물리 전개의 5·30·60초 상태를 각각 복원하고 1초 이어 달린 확인에서 기준 궤적과의 최대 위치 차이는 {err:.3g} m였다. 경보 분기에서 가스 시계 복원 후 원래 센서 농도와의 최대 차이는 {S['maximum_prefix_transport_error_ppm']:.3g} ppm이었다. 이는 물리·가스 분기 재현 기능 확인이며 실측 대조 검증은 아니다.")
p('상세 장비와 부속 고체는 v5와 같고 충돌·레이저 가림에 반영했다. 가스 격자는 배관·정압계량 0.10 m, 나머지 0.20 m이며 가는 부품은 부분 체적으로 반영했다. 정상 잠재유동과 GADEN 필라멘트 모델에는 실내외 난류 후류·부력·재순환의 완전한 해상이 없다. 기존 탱크 격자 민감도 계산은 v5에 보존했으나 이번 폐루프 전 조합의 격자 독립성을 새로 입증한 것은 아니다.')
p('누출은 정해진 질량 유량의 유효 점원이다. 배관 내부 압력과 누출구 형상에 따른 고압 제트, 이동하는 로봇에 의한 유동 교란은 생략했다. 두 바람 조건은 가스장에 적용했고 로봇 몸체의 풍하중은 추가하지 않았다.')
p('레이저는 정적 형상의 첫 반사점까지 선적분하며 30 m 범위와 영역 내 반사점을 요구한다. 반사율·태양광·짐벌 회전 제한·로봇 자체 가림·센서 탑재 무게는 이상화했다. 센서 문턱과 잡음은 시험 가정이며 실장 센서의 교정된 성능을 대신하지 않는다.')
p('농도와 선적분값은 배경 메탄을 제거한 누출 증가분이다. 대기 배경의 공간·시간 변화와 배경 추정 오차는 별도로 넣지 않았다. 따라서 0.55 ppm과 5 ppm·m 문턱을 현장 센서의 절대 농도 경보 설정으로 옮겨 쓰지 않는다.')
p('역추정은 실제 누출 위치를 포함한 알려진 977개 후보 중 하나를 고르는 단일 정상 Gaussian 템플릿이다. GADEN 전방 모델과 역추정 모델의 차이, 제한된 후보 집합과 형상 가림이 오차에 영향을 준다. 작은 오차나 정확한 후보 일치는 현장 센서의 절대 위치 정밀도가 아니다. 3곳 재측정이 항상 충분하거나 최적인 것도 아니다.')
p('로봇의 위치·자세와 정적 장애물 지도는 정확히 안다고 가정했다. SLAM·오도메트리 오차와 지도 변경은 넣지 않았다. 정상 역추정 템플릿이 점 센서의 응답 지연과 장애물 주변 유동을 완전히 재현하지도 않는다. 따라서 이번 순위와 오차는 이 이상화된 관측·지도 조건에 한정된다.')
p('Go2와 G1의 차이는 형상·센서 높이·로봇별 공개 정책·선택된 경로가 결합된 효과다. 로봇 본체 성능만 분리한 순위나 실제 제작사 제어기의 성능으로 일반화하지 않는다.')
p('다음 보완은 실패한 접근 경로의 추종 여유, 재측정 지점의 정보량·높이·가시선 제약, 고가 벤트의 관측 플랫폼을 우선 검토하는 것이다. 훈련은 센서 탑재·마찰·경사 조건을 정한 뒤 실제 정책의 실패를 분리해 필요성을 판단한다. 이번에는 정책을 재훈련하지 않고 같은 정책에서 경로와 측정 의사결정의 성능을 비교했다.')
p('첫 경보 이전의 경로와 측정이 같으므로 초기 미탐을 줄이려면 경보 이전 순찰·조준 방향·센서 높이를 바꾸는 별도 비교가 필요하다. 경보 후 재측정만으로 초기 미탐을 개선했다고 주장하지 않는다.')
p('현재 기록은 관절 상태·위치·점 농도·레이저 최대값·추정·단계 이벤트를 포함한 학습용 자료의 기반이다. 경보 이후 모든 제어 주기의 정책 입출력과 레이저 8방향 전체 원시값을 완비한 데이터셋은 별도로 수집·변환해야 한다. 기록 축적과 정책 학습 완료를 구분한다. 기화·공급 사례의 방출은 메탄 기체측 누출이며 LNG 액체 유출이나 극저온 기화 열전달은 평가하지 않았다.')
p('learning-episode-index.csv에는 두 방식의 1,560개 에피소드 참조와 상태·측정 파일, 누출·종료 라벨을 정규화해 기록했다. learning-data-schema.json은 실제로 보유한 항목과 빠진 항목을 구분한다. 동일 시설·누출점의 잡음·로봇·방식 변형을 학습과 검증에 무작위로 나눠 독립 표본처럼 쓰지 않도록 분할 그룹을 제공했다.')

h('7. 결과 파일과 재현')
p('실행: review-v3/run_resurvey_v6.py. 평가는 analyze_resurvey_v6.py, 관절 상태 캡처는 capture_resurvey_v6.py다. 컨테이너 plant-model-review의 /data는 호스트 results/plant-models에 연결된다. 기존 v5 시설·모델·정책·가스장과 결과는 변경하지 않았다. 실행 입력 해시와 환경은 run-manifest.json에 기록했다.')
p('계산 도중 Docker 실행 환경이 종료되어 완료된 378쌍과 NPZ 540개를 무결성 확인한 뒤 재개했다. 손상된 NPZ는 없었다. 완료 기록은 재사용하고 미완료 분기만 같은 저장 물리 상태에서 다시 실행했다. 수치 조건은 유지하고 동시 물리 작업 수를 6개로 낮췄다. 이 실행 환경 중단은 로봇의 정체·전도나 검지 실패와 구분했다.')
table(['파일','내용'],[
 ['comparison-summary.json / sensor-summary.csv','24조건 검지와 위치 오차, 접근·실패 집계'],
 ['trial-comparison.csv / condition-comparison.csv','잡음 반복별 결과와 누출·바람별 과반 비교'],
 ['paired-results-enriched.json','종료 시점·같은 시각 비교, 3D 거리 평가와 이벤트'],
 ['시설/로봇/*-seed*.json / .csv / -poses.npz','분기 결과·경보 이후 측정·저장된 실제 관절 자세'],
 ['fixed-physical-prefix.npz','경보 이전의 공유 물리 상태·센서 위치와 고정 순찰 전체'],
 ['report-images / report-captures','고정 사례 30장과 벤트 2장, 자세·시각·출처·모델 해시'],
 ],[2.7,3.8])
h('8. 실제 물리 실행 경로')
p('동일한 대표 사례의 평면 경로다. 초록은 고정 순찰, 주황은 경보 후 재측정·접근, 별은 평가에만 사용하는 실제 누출점, ×는 최종 융합 추정이다. 회색은 높이 0.2–1.6 m 고체의 단순 평면 투영이며 보행 계획의 팽창 여유를 그린 것은 아니다. 평면도에는 누출 높이를 생략했으며 3차원 거리는 본문 수치로 평가한다.')
p('캡처는 시설별 첫 번째 플랜지 누출, metec-se 바람, 시드 17로 미리 고정했다. 경보·두 번째 재측정 도착·종료 상태의 실제 저장 자세를 사용했다. 중간 단계에 도달하지 못하면 최종 상태로 대체하고 메타데이터에 기록했다. 뒤의 시험 화면에는 두 로봇의 최종 상태를, 캡처 묶음에는 모든 단계를 제공한다. 가스 구름은 그리지 않았다.')
for case in LABEL:
 pic(BASE/'report-charts'/f'{case}_routes.png',f'{LABEL[case]}: 두 로봇은 각각 독립 실행. 원본 고해상도 PNG와 SVG 제공.',6.3)
doc.add_heading('저장탱크 상부 벤트 관측 결과',2);md.extend(['### 저장탱크 상부 벤트 관측 결과',''])
p('각 셀은 잡음 3회 중 횟수다. 관측 위치 확인과 실제 누출원 1.5 m 이내 접근을 구분했다. 미탐 조건은 확인과 접근의 분모에도 남겼다.')
ventkeys=sorted({(r['scenario'],r['wind']) for r in POS if r['facility']=='tank_storage' and 'vent_cap' in r['scenario']});ventrows=[]
for scenario,wind in ventkeys:
 trials={robot:[r for r in POS if r['facility']=='tank_storage' and r['robot']==robot and r['scenario']==scenario and r['wind']==wind] for robot in ['go2','g1']}
 counts={robot:[sum(r['adaptive']['sensors']['fused']['detected'] for r in rr),sum(r['adaptive']['status']=='approach_station_confirmed' for r in rr),sum(r['adaptive']['verified_resurvey_and_source_approach_3d'] for r in rr)] for robot,rr in trials.items()}
 ventrows.append([trials['go2'][0]['source_id'],wind,f"{counts['go2'][0]}/3",f"{counts['g1'][0]}/3",f"{counts['go2'][1]}/3",f"{counts['g1'][1]}/3",f"Go2 {counts['go2'][2]}/3\nG1 {counts['g1'][2]}/3"])
table(['누출점','바람','Go2 검지','G1 검지','Go2 관측 확인','G1 관측 확인','실제 3D 접근'],ventrows,[.7,1.0,.7,.7,.9,.9,1.4])
for i,case in enumerate(LABEL,1):
 h(f'시험 화면 {i}. {LABEL[case]}',True)
 for robot in ['go2','g1']:
  rec=json.loads((BASE/'report-captures'/f'{case}_{robot}_final.json').read_text());caption=f"{robot.upper()}, t={rec['capture_time_s']:.2f}초. {STATUS.get(rec['status'],rec['status'])}, 재측정 {rec['retest_stations']}곳. 실제 누출원 3D 접근: {'완료' if rec['actual_source_3d_approach'] else '미완료'}."
  pic(BASE/'report-images'/f'{case}_{robot}_final.png',caption)
name='가스시설_Go2_G1_재측정접근_비교보고서_v6';reportdir=BASE/'draft-layout' if DRAFT else BASE;reportdir.mkdir(exist_ok=True);doc.save(reportdir/(name+'.docx'));(reportdir/(name+'.md')).write_text('\n'.join(md),encoding='utf-8');print(json.dumps({'report':name,'paired_cases':len(R),'mean_fixed_error_m':ef,'mean_adaptive_error_m':ea},ensure_ascii=False))
