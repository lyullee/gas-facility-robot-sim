"""Government-style concise Korean report; existing v6 results only."""
from pathlib import Path
import json,statistics
from docx import Document
from docx.shared import Mm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'results/plant-models/rotterdam/gas-facilities-v6-resurvey';OUT=BASE/'government-brief';OUT.mkdir(exist_ok=True)
S=json.loads((BASE/'comparison-summary.json').read_text());R=json.loads((BASE/'paired-results-enriched.json').read_text());G=[r for r in S['summary'] if r['channel']=='fused'];P=[r for r in R if r['source_id']]
LABEL={'gas_pipeline':'가스배관','regulation_metering':'정압·계량','tank_storage':'저장탱크','compression_station':'압축기','vaporizer_supply':'기화·공급'}
doc=Document();sec=doc.sections[0];sec.page_width=Mm(210);sec.page_height=Mm(297);sec.top_margin=Mm(20);sec.bottom_margin=Mm(18);sec.left_margin=sec.right_margin=Mm(20);sec.header_distance=Mm(8);sec.footer_distance=Mm(9)
for name in ['Normal','Title','Heading 1','Heading 2','Caption','Footer']:
 st=doc.styles[name];st.font.name='Malgun Gothic';st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Malgun Gothic');st.font.color.rgb=RGBColor(0,0,0);st.font.size=Pt(18 if name=='Title' else 14 if name=='Heading 1' else 11.5);st.paragraph_format.line_spacing=1.18;st.paragraph_format.space_after=Pt(6)
for name in ['Heading 1','Heading 2']:doc.styles[name].paragraph_format.space_before=Pt(13);doc.styles[name].paragraph_format.keep_with_next=True
doc.styles['Caption'].font.size=Pt(9);doc.styles['Caption'].font.bold=False;doc.styles['Caption'].paragraph_format.keep_with_next=False
for b in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):b.set(qn('w:val'),'nil')
foot=sec.footer.paragraphs[0];foot.alignment=1;foot.add_run('— ');f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');foot._p.append(f);foot.add_run(' —')
md=[]
def p(text,label=None):
 x=doc.add_paragraph()
 if label:x.add_run(label+' ').bold=True
 x.add_run(text);md.extend([(label+' ' if label else '')+text,'']);return x
def h(s):doc.add_heading(s,1);md.extend(['## '+s,''])
def sub(s):x=doc.add_paragraph();x.paragraph_format.keep_with_next=True;x.add_run('□ '+s).bold=True;md.extend(['### '+s,''])
def bullet(text):
 x=p(text,'○');x.paragraph_format.left_indent=Mm(3);x.paragraph_format.first_line_indent=Mm(-3);return x
def note(text):
 x=p('※ '+text);x.paragraph_format.space_after=Pt(5)
 for r in x.runs:r.font.size=Pt(9)
def table(headers,rows,widths):
 t=doc.add_table(rows=1,cols=len(headers));t.autofit=False
 for c,w in zip(t.columns,widths):c.width=Mm(w)
 for c,s in zip(t.rows[0].cells,headers):c.text=str(s)
 header=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(header)
 for row in rows:
  for c,s in zip(t.add_row().cells,row):c.text=str(s)
 for i,row in enumerate(t.rows):
  no=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(no)
  for j,(c,w) in enumerate(zip(row.cells,widths)):
   c.width=Mm(w);props=c._tc.get_or_add_tcPr();b=OxmlElement('w:tcBorders')
   for side in ['top','bottom','left','right']:
    e=OxmlElement('w:'+side);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'A6A6A6');b.append(e)
   props.append(b)
   if i==0:sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E7E6E6');props.append(sh)
   for par in c.paragraphs:
    par.paragraph_format.space_before=Pt(3);par.paragraph_format.space_after=Pt(3);par.paragraph_format.line_spacing=1.05
    if i==0:par.paragraph_format.keep_with_next=True
    for r in par.runs:r.font.size=Pt(9);r.bold=i==0
 md.extend(['| '+' | '.join(str(x).replace('\n','<br>') for x in headers)+' |','| '+' | '.join(['---']*len(headers))+' |']);md.extend('| '+' | '.join(str(x).replace('\n','<br>') for x in row)+' |' for row in rows);md.append('')
def pic(path,caption):
 x=doc.add_paragraph();x.alignment=1;x.paragraph_format.keep_with_next=True;x.add_run().add_picture(str(path),width=Mm(166));doc.add_paragraph(caption,'Caption');md.extend([f'![{caption}]({path.relative_to(BASE).as_posix()})',''])
title=doc.add_paragraph(style='Title');title.alignment=1;title.add_run('가스시설 점검로봇 도입 사전검토\n3D 가상환경 시험 결과');md+=['# 가스시설 점검로봇 도입 사전검토 3D 가상환경 시험 결과','']
x=p('대상: 4족보행로봇 Go2 및 휴머노이드 G1 / 근거: v6 완료 결과');x.alignment=1
for r in x.runs:r.font.size=Pt(10)

sub('보고 요지')
bullet('5개 가스시설의 3D 가상환경에서 순찰 → 가스 검지 → 주변 3곳 재측정 → 의심 설비 관측 위치 접근 기능을 구현하고, 고정 순찰과 비교 시험함.')
bullet('누출·비누출 130개 환경 조건을 구성함. 두 로봇과 센서 잡음 3회 반복을 포함한 비교는 780쌍이며, 이동·측정·관절 상태 및 종료 사유를 기록함.')
bullet('양성 720회 중 재측정·관측 위치 확인 632회(87.8%), 실제 누출원과 최종 센서 거리 1.5 m 이내 접근 441회(61.3%)를 확인함. 두 성과는 별도 지표임.')
bullet('전체 평균 위치 오차는 감소했으나 주 대상인 가스배관의 평균 오차는 두 로봇 모두 증가함. 현재 결과는 사전검토 자료로 활용하고, 배관 재측정 전략과 실패 경로 보완 후 현장 대조시험이 필요함.')

h('Ⅰ. 추진 개요')
p('가스시설에 로봇을 도입하기 전, 시설 형상·통로·센서 높이에 따른 점검 가능성과 검지·위치 추정·접근 기능의 한계를 가상환경에서 확인하고자 함. 가스배관을 주 대상으로 하며 밀집 플랜트는 평가에서 제외함.','1. 목적')
p('가스배관, 정압·계량, 저장탱크, 압축기, 기화·공급의 5개 상세 가상시설에 Go2·G1 모델과 공개 보행 정책을 적용함. 새 보행 정책 학습은 실시하지 않음.','2. 구현 범위')
note('시험장은 Unitree 형상·공개 정책을 사용하는 사용자 정의 MuJoCo 환경과 GADEN 가스 모델의 연결 구성임. 실제 시설 도면·실측 성능 또는 제작사 인증 결과를 의미하지 않음.')

h('Ⅱ. 시험 설계 및 평가 방법')
sub('시험 조건 및 집계 기준')
table(['구분','내용'],[
 ['대상 로봇·시설','Go2·G1, 5개 시설. 상세 장비·부속을 충돌·광선 가림·가스 체적 계산에 반영'],
 ['누출·바람','시설당 12개 단일 메탄 누출점, 30 g/h, 기존 두 바람 벡터 유지'],
 ['환경 조건','누출 5×12×2=120종, 비누출 5×2=10종, 총 130종'],
 ['로봇·반복','130종×2로봇=260조건, 잡음 3회=780쌍. 양성 720쌍·비누출 60쌍'],
 ['비교 방법','고정 순찰과 경보 후 재측정·접근. 양쪽 최대 240초, 첫 경보까지 같은 경로·측정'],
 ['측정·문턱','1초 간격, 레이저 8방향/초. 배경 증가분 기준 점 0.55 ppm 연속 2회, 레이저 5 ppm·m'],
 ],[30,140])
note('바람의 이동 방향 벡터: metec-se=(0.7396, −0.3259), metec-nw=(−0.8675, 1.0693) m/s. 잡음 시드 17·43·89는 동일 가스장에 대한 반복이며 독립 난류 시험이 아님.')
sub('경보 후 동작과 판정')
bullet('현재 측정값으로 상위 누출 후보를 추정하고, 도달 가능한 지점 중 후보 간 예측값 차이가 큰 위치를 선택함. 3곳에 이동하여 각각 3초 이상 재측정함.')
bullet('융합 추정 위치의 수평 약 1 m 주변에서 도달 가능한 관측 위치로 이동하고 5초 확인함. 실제 누출 좌표는 경로 선택에 제공하지 않고 사후 평가에만 사용함.')
bullet('검지수는 누출 12곳×두 바람의 24조건 중 잡음 3회 과반 경보 기준임. 위치 오차는 실제 표면 누출 좌표와 추정 좌표의 3차원 거리이며 미탐을 0 m로 처리하지 않음.')
bullet('관측 위치 확인은 재측정 3곳·이동·5초 확인의 완료를 의미함. 실제 접근은 여기에 최종 센서–실제 누출원 거리 1.5 m 이내를 추가한 별도 지표임.')
note('1 m 목표 이격과 1.5 m 평가는 실험 설계값이며 실제 가스시설 작업의 안전거리 기준이 아님. 지상 시험으로 계단·사다리 등반은 검증하지 않음.')

h('Ⅲ. 주요 시험 결과')
sub('검지 및 위치 추정')
bullet('점·레이저 중 어느 센서든 경보한 조건은 양쪽 모두 224/240조건(93.3%)임. 첫 경보까지 경로·측정이 같으므로 이번 설계로 초기 검지율 개선을 주장할 수 없음. 비누출 오경보는 양쪽 모두 0/60회임.')
bullet('검지된 양성 반복의 종료 시점 평균 융합 오차는 고정 0.79 m, 재측정 0.42 m임. 재측정과 같은 마지막 측정 시각에서의 고정 오차는 0.47 m로, 종료 시점 차이를 함께 고려해야 함.')
table(['시설','로봇','융합 검지\n고정=재측정','종료 오차(m)\n고정→재측정','동일 시각 오차(m)\n고정→재측정'],[[LABEL[r['facility']],r['robot'].upper(),f"{r['fixed_detected']}/24",f"{r['fixed_error_m']:.2f}→{r['adaptive_error_m']:.2f}",f"{r['fixed_fused_error_at_adaptive_end_m']:.2f}→{r['adaptive_fused_error_at_end_m']:.2f}"] for r in G],[27,18,35,43,47])
note('종료 오차는 공통 검지 조건의 조건별 평균, 동일 시각 오차는 같은 검지 반복의 평균임. 레이저를 포함한 융합 결과이며 점 센서 단독 검지 개선을 뜻하지 않음.')
bullet('주 대상 배관은 Go2 0.33→0.51 m, G1 0.27→0.46 m로 평균 오차가 증가함. 관측 위치 이동 완료와 위치 추정 개선은 서로 다른 성과이며, 현재 재측정 전략을 배관에 그대로 확대 적용하기 어려움.')

sub('재측정·접근 및 실패')
table(['시설','Go2 관측 확인','G1 관측 확인','Go2 실제 접근','G1 실제 접근'],[[LABEL[r['facility']],f"{r['approach_confirmed_trials']}/72",f"{G[i+1]['approach_confirmed_trials']}/72",f"{r['verified_3d_trials']}/72",f"{G[i+1]['verified_3d_trials']}/72"] for i,r in enumerate(G) if r['robot']=='go2'],[34,34,34,34,34])
bullet('양성 720회의 종료는 관측 위치 확인 632회, 무경보 48회, 시간 초과 17회, 정체 13회, 전도 9회, 몸체 접촉 중단 1회임. 미탐·실패도 접근 지표의 분모에 포함함.')
bullet('저장탱크 상부 벤트 3곳×두 바람의 6조건 중 과반 검지는 로봇별 1조건임. 검지된 벤트의 지상 관측 위치 확인은 가능했으나 실제 3D 접근은 모두 미완료임.')
note('정체는 이동 중 5초 간격 진척 0.06 m 미만이 3회 지속될 때 판정함. 실제 접근 거리 기준을 1.0/1.5/2.0 m로 바꾸면 완료는 각각 148/441/492회로 달라짐.')

sub('대표 실행 화면')
pic(BASE/'preview-pipeline.jpg','그림 1. 배관 첫 플랜지 누출, metec-se, 시드17의 실제 저장 자세. 두 로봇은 별도 실행이며 전체 성능은 결과표로 평가함.')

h('Ⅳ. 성과 활용 및 보완사항')
sub('확보 성과')
bullet('5개 시설에서 순찰·검지·재측정·관측 위치 접근의 연계 기능과 실패를 물리 실행 기록으로 확인함. 3D 보기, 원본 캡처 32장, 시설별 비교 도판 5장 및 조건별 CSV를 확보함.')
bullet('이동·관절 상태·측정·추정·단계 이벤트·누출/비누출·종료 라벨을 축적함. 두 방식의 기록을 참조하는 에피소드 목록 1,560개와 데이터 항목 설명을 작성함.')
note('1,560개는 독립 환경 수가 아닌 방식별 기록 참조 수임. 저수준 정책의 모든 제어주기 입출력과 경보 후 레이저 8방향 전체 원시값은 미완비이며, 신규 정책 학습을 완료한 자료로 표현하지 않음.')
sub('해석 범위와 한계')
bullet('정확한 지도·로봇 위치, 이상화한 레이저 반사·회전·탑재 조건을 가정함. SLAM 오차, 센서 하중·진동·태양광·반사율 영향은 평가하지 않음.')
bullet('정상 잠재유동·필라멘트 가스 모델을 사용하여 난류·부력·재순환·고압 제트와 로봇 유동 교란을 충분히 해상하지 않음. 기화·공급 사례는 메탄 기체 누출임.')
bullet('실제 누출 위치를 포함한 알려진 977개 후보에서 위치를 선택함. 작은 계산 오차를 현장 절대 정밀도로 해석할 수 없으며, Go2·G1 차이는 형상·정책·센서 높이·경로의 결합 효과임.')

h('Ⅴ. 향후 추진 계획')
table(['우선순위','보완 과제','확인 기준'],[
 ['1. 배관 핵심 기능','후보 정보량·가시선·높이를 고려한 재측정 위치와 종료·재계획 기준 보완','같은 누출·바람에서 평균·큰 오차가 줄고 1 m 내 추정 성공이 유지·증가하는지 비교'],
 ['2. 이동 안정성','정압·계량 Go2 전도·정체와 기화·공급 G1 접촉 경로의 여유·회전 추종 보완','기존 실패를 포함한 전 조건에서 전도·접촉·정체 재발 여부 확인'],
 ['3. 고가 누출 관측','상부 벤트 시야·관측 높이·원격 측정 배치 검토','초기 검지 누락과 실제 3D 접근 불가를 분리해 평가'],
 ['4. 현장 대조·데이터','실측 치수·바람·센서·탑재 조건 반영, 제어·광선 원시 기록 확충','가상/실측 오차 확인 후 현장 도입·추가 훈련 필요성 판단'],
 ],[29,65,76])
p('현재 결과는 시범 도입 범위와 보완 우선순위를 정하는 사전검토 자료로 활용함. 배관의 위치 추정 악화와 물리 실패를 우선 보완하고, 실측 대조 전에는 현장 도입 적합성을 확정하지 않음.','종합 의견')
note('자료 근거: v6 comparison-summary.json, paired-results-enriched.json, trial-comparison.csv, delivery-validation.json. 물리 전개 10개 공유 상태에서 경보별 672개 분기를 실행했으며 복원 오차·시계 일치를 확인함. 독립 환경 780회의 시험으로 해석하지 않음.')
name='가스시설_점검로봇_사전검토_결과보고_정부보고형식';doc.save(OUT/(name+'.docx'));(OUT/(name+'.md')).write_text('\n'.join(md),encoding='utf-8');print(json.dumps({'docx':str(OUT/(name+'.docx'))},ensure_ascii=False))
