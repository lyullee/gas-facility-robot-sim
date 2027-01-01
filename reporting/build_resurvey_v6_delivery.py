"""Publish the completed paired benchmark, sources and actual-state capture pack."""
from pathlib import Path
import csv,hashlib,json,shutil,zipfile,sys
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'results/plant-models/rotterdam/gas-facilities-v6-resurvey';V5=BASE.with_name('gas-facilities-v5')
LABEL={'gas_pipeline':'가스배관','regulation_metering':'정압·계량','tank_storage':'저장탱크','compression_station':'압축기','vaporizer_supply':'기화·공급'}
S=json.loads((BASE/'comparison-summary.json').read_text());assert S['paired_cases']==780
CAP=BASE/'report-captures';DATA={}
for case,name in LABEL.items():
 folder=BASE/'models'/case;folder.mkdir(parents=True,exist_ok=True)
 for filename in ['facility.glb','facility-preview.png']:shutil.copyfile(V5/case/filename,folder/filename)
 DATA[case]={'name':name,'sources':json.loads((V5/case/'run/selected-sources.json').read_text()),'robots':{}}
 for robot in ['go2','g1']:
  root=BASE/case/robot;prefix=json.loads((CAP/f'{case}_{robot}_alarm.json').read_text());stem='01_flange_gasket-metec-se-seed17'
  rows=list(csv.DictReader((root/(stem+'.csv')).open())) if (root/(stem+'.csv')).exists() else []
  # The fixed trace is exported by the manifest builder from the saved prefix.
  fixed=json.loads((root/'fixed-route.json').read_text())
  DATA[case]['robots'][robot]={'captures':{stage:json.loads((CAP/f'{case}_{robot}_{stage}.json').read_text()) for stage in ['alarm','resurvey','final']},'stats':next(r for r in S['summary'] if r['facility']==case and r['robot']==robot and r['channel']=='fused'),'fixed':fixed,'adaptive':[[float(row[k]) for k in ['x_m','y_m','base_z_m']] for row in rows]}
html=r'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>5개 가스시설 재측정·접근 비교</title>
<style>*{box-sizing:border-box}body{margin:0;background:#edf1f1;color:#233638;font:15px/1.65 'Malgun Gothic',sans-serif}main{max-width:1500px;margin:auto;padding:24px}h1{margin:0;font-size:28px}header p{color:#53686a}select,button,a.button{font:inherit;border:1px solid #bdcbcd;background:white;border-radius:6px;padding:8px 12px;cursor:pointer}nav{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0}.workspace{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:16px}.stage{height:640px;position:relative;overflow:hidden;background:#cbd5d9;border-radius:8px}.stage canvas{display:block}.stage>img{position:absolute;width:100%;height:100%;object-fit:contain;pointer-events:none}.badge{position:absolute;top:12px;left:12px;background:#ffffffed;padding:8px 12px;border-radius:5px;font-size:13px}.side{background:white;padding:20px;border:1px solid #cfd9db;border-radius:8px}h2{font-size:21px;margin:0 0 10px}table{width:100%;border-collapse:collapse;font-size:13px}td{border-bottom:1px solid #dae2e3;padding:7px 3px}label{display:block;margin:10px 0}.minor{font-size:13px;color:#53686a}a{color:#216e65}.gallery{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:22px}.gallery img{width:100%;display:block}.gallery article{background:white;border:1px solid #d1dcdd;border-radius:7px;overflow:hidden}.gallery p{margin:8px 12px}hr{border:0;border-top:1px solid #dae3e4;margin:18px 0}@media(max-width:1050px){.workspace{grid-template-columns:1fr}.stage{height:520px}}@media(max-width:650px){main{padding:12px}.gallery{grid-template-columns:1fr}h1{font-size:22px}}</style>
<main><header><h1>가스시설 Go2·G1 재측정·접근 비교</h1><p>5개 상세 시설, 누출 12곳, 두 바람, 30 g/h. 최대 240초 고정 순찰과 경보 후 재측정·접근을 비교했습니다.</p></header>
<nav><select id="facility"></select><select id="robot"><option value="go2">Go2</option><option value="g1">G1</option></select><select id="phase"><option value="alarm">경보 시점</option><option value="resurvey">재측정 중간 상태</option><option value="final" selected>최종 상태</option></select><button id="whole">시설 전체</button><button id="close">로봇 확대</button></nav>
<div class="workspace"><section><div class="stage" id="stage"><img id="poster" alt="실제 저장 자세 렌더링"><div class="badge" id="badge">준비 중</div></div><p class="minor" id="status">3D 준비 중</p></section><aside class="side"><h2 id="name"></h2><p id="capture"></p><div id="metrics"></div><label><input type="checkbox" id="routes" checked> 경로: 초록 고정, 주황 재측정</label><label><input type="checkbox" id="sources"> 대표 누출 위치 12곳</label><p class="minor">화면은 미리 정한 첫 플랜지 누출·metec-se·시드17의 실제 저장 관절 자세입니다. 누출 좌표는 평가·표시용이며 경로 계획에는 주지 않았습니다. 전체 누출 결과는 보고서와 CSV를 확인하세요.</p><hr><a id="png" download>이 시점 캡처 PNG</a><br><a href="가스시설_Go2_G1_재측정접근_비교보고서_v6.pdf">비교 보고서 PDF</a><br><a href="5개시설_재측정접근_보고서와캡처_v6.zip">보고서·캡처 묶음</a><hr><p class="minor">관측 위치 도착과 실제 누출원 3D 접근은 다릅니다. 지상 시험이며 상부 벤트 등반은 검증하지 않았습니다. 가스 확산·센서·후보 기반 역추정은 이상화한 가상 시험입니다.</p></aside></div><div class="gallery" id="gallery"></div></main>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.1/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.1/examples/jsm/"}}</script><script id="data" type="application/json">PAYLOAD</script>
<script type="module">
import * as THREE from 'three';import {OrbitControls} from 'three/addons/controls/OrbitControls.js';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
const DATA=JSON.parse(document.getElementById('data').textContent),el=id=>document.getElementById(id),stage=el('stage'),scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(45,1,.03,200),renderer=new THREE.WebGLRenderer({antialias:true}),loader=new GLTFLoader();renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setSize(stage.clientWidth,stage.clientHeight);renderer.setClearColor(0xcbd5d9);renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1;stage.prepend(renderer.domElement);scene.environment=new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(),.025).texture;scene.add(new THREE.HemisphereLight(0xf5fbff,0x66675b,1.2));const sun=new THREE.DirectionalLight(0xfff8e9,2.7);sun.position.set(8,20,12);scene.add(sun);const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;const objects=new THREE.Group();scene.add(objects);let key='gas_pipeline',robot='go2',phase='final',facilityModel=null,ticket=0,overlays=null;
const transform=p=>new THREE.Vector3(p[0],p[2],-p[1]);const statusName={approach_station_confirmed:'관측 위치 도착·확인',stalled:'정체',body_collision:'몸체 접촉 중단',fell:'전도',budget_complete:'240초 종료',no_alarm_budget_complete:'무경보 종료',no_approach_route:'접근 경로 없음',no_resurvey_route:'재측정 경로 없음'};
for(const [k,f] of Object.entries(DATA)){const o=document.createElement('option');o.value=k;o.textContent=f.name;el('facility').append(o)}
function whole(){if(!facilityModel)return;const b=new THREE.Box3().setFromObject(facilityModel),c=b.getCenter(new THREE.Vector3()),s=b.getSize(new THREE.Vector3()).length();controls.target.copy(c);camera.position.copy(c).add(new THREE.Vector3(.48,.35,.55).multiplyScalar(s));controls.update()}
function close(){const p=transform(DATA[key].robots[robot].captures[phase].base_xyz_m);controls.target.copy(p).add(new THREE.Vector3(0,.5,0));camera.position.copy(p).add(new THREE.Vector3(3.8,2.5,4.8));controls.update()}
function dispose(g){g.traverse(n=>{n.geometry?.dispose();if(n.material)for(const m of Array.isArray(n.material)?n.material:[n.material])m.dispose()});g.removeFromParent()}
function overlay(){if(overlays)dispose(overlays);overlays=new THREE.Group();scene.add(overlays);const info=DATA[key].robots[robot];if(el('routes').checked){for(const [route,color] of [[info.fixed,0x279777],[info.adaptive,0xd87426]]){if(route.length<2)continue;const points=route.map(p=>transform([p[0],p[1],.08]));overlays.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),new THREE.LineBasicMaterial({color,depthTest:false,transparent:true,opacity:.9})))}}if(el('sources').checked){for(const s of DATA[key].sources){const m=new THREE.Mesh(new THREE.SphereGeometry(.11,12,8),new THREE.MeshBasicMaterial({color:0xbf3030,depthTest:false}));m.position.copy(transform(s.true_surface_xyz_m));overlays.add(m)}}}
async function load(){const token=++ticket;for(const c of [...objects.children])dispose(c);facilityModel=null;const f=DATA[key],info=f.robots[robot],rec=info.captures[phase],s=info.stats;el('poster').src=`report-images/${key}_${robot}_${phase}.png`;el('poster').hidden=false;el('png').href=el('poster').src;el('name').textContent=f.name+' / '+robot.toUpperCase();el('badge').textContent=`t=${rec.capture_time_s.toFixed(2)}초 · ${statusName[rec.status]||rec.status}`;el('capture').textContent=`시점: ${phase==='alarm'?'경보':phase==='resurvey'?'재측정 중간':'종료'} / 재측정 ${rec.retest_stations}곳 / 실제 3D 접근 ${rec.actual_source_3d_approach?'완료':'미완료'}`;
el('metrics').replaceChildren();const table=document.createElement('table');for(const row of [['전체 양성 반복','72회'],['융합 검지',`${s.fixed_detected}→${s.adaptive_detected}/24`],['고정→재측정 오차',`${s.fixed_error_m?.toFixed(2)??'—'}→${s.adaptive_error_m?.toFixed(2)??'—'} m`],['관측 위치 확인',`${s.approach_confirmed_trials}/72`],['엄격한 실제 3D 접근',`${s.verified_3d_trials}/72`]]){const tr=document.createElement('tr');for(const text of row){const td=document.createElement('td');td.textContent=text;tr.append(td)}table.append(tr)}el('metrics').append(table);el('gallery').replaceChildren();for(const stageKey of ['alarm','resurvey','final']){const a=document.createElement('article'),img=document.createElement('img'),p=document.createElement('p');img.src=`report-images/${key}_${robot}_${stageKey}.png`;p.textContent=`${stageKey==='alarm'?'경보':stageKey==='resurvey'?'재측정 중간':'최종'} / t=${info.captures[stageKey].capture_time_s.toFixed(2)}초`;a.append(img,p);a.onclick=()=>{phase=stageKey;el('phase').value=phase;load()};el('gallery').append(a)}overlay();el('status').textContent='3D 불러오는 중';try{const [fac,rob]=await Promise.all([loader.loadAsync(`models/${key}/facility.glb`),loader.loadAsync(`report-captures/${key}_${robot}_${phase}.glb`)]);if(token!==ticket){dispose(fac.scene);dispose(rob.scene);return}facilityModel=fac.scene;objects.add(fac.scene,rob.scene);whole();el('poster').hidden=true;el('status').textContent='마우스로 회전·확대·이동. 정지 자세와 전체 경로를 표시하며 실시간 가스 농도나 동영상이 아닙니다.'}catch(e){el('status').textContent='3D 연결을 확인해 주세요. 실제 자세의 PNG와 보고서는 아래 링크에서 볼 수 있습니다.';console.error(e)}}
el('facility').onchange=()=>{key=el('facility').value;load()};el('robot').onchange=()=>{robot=el('robot').value;load()};el('phase').onchange=()=>{phase=el('phase').value;load()};el('whole').onclick=whole;el('close').onclick=close;el('routes').onchange=overlay;el('sources').onchange=overlay;new ResizeObserver(()=>{renderer.setSize(stage.clientWidth,stage.clientHeight);camera.aspect=stage.clientWidth/stage.clientHeight;camera.updateProjectionMatrix()}).observe(stage);function animate(){requestAnimationFrame(animate);controls.update();renderer.render(scene,camera)}animate();load();window.resurveyReview={scene,camera,controls};
</script></html>'''
html=html.replace('${statusName[rec.status]||rec.status}','저장 자세').replace('/ 재측정 ${rec.retest_stations}곳 / 실제 3D 접근','/ 전체 실행 결과: 재측정 ${rec.retest_stations}곳 / 실제 3D 접근')
html=html.replace("phase==='resurvey'?'재측정 중간':'종료'","phase==='resurvey'?(rec.retest_stations===0?'중간 미도달, 최종 자세':'재측정 중간'):'종료'").replace("stageKey==='resurvey'?'재측정 중간':'최종'","stageKey==='resurvey'?(info.captures[stageKey].retest_stations===0?'중간 미도달, 최종 자세':'재측정 중간'):'최종'")
(BASE/'index.html').write_text(html.replace('PAYLOAD',json.dumps(DATA,ensure_ascii=False,separators=(',',':'))),encoding='utf-8')
readme='''# 5개 가스시설 경보 후 재측정·접근 v6

고정 순찰과 경보 후 3곳 재측정·추정 관측 위치 접근·5초 확인을 같은 최대 240초 예산으로 비교했다. 양성 720쌍과 무누출 60쌍이다. 두 방식은 첫 경보까지 동일하므로 융합 검지율 증가는 이 설계로 주장할 수 없다. 위치 오차, 재측정·접근, 물리 실패, 실제 3차원 거리를 비교한다.

잡음 3회는 독립 난류 반복이 아니다. 10개 공유 물리 순찰 전개에서 경보별 전체 상태를 복원해 분기했다. 원본 v5는 그대로 보존했다. 지상 시험이며 탱크 상부 벤트 도달이나 사다리 등반은 검증하지 않았다. 센서와 가스·역추정 모델은 보고서에 설명한 가상 시험 가정이다.

서로 다른 환경 설정은 누출 120종과 비누출 10종의 130종이다. 로봇별 260조건, 잡음 3회 반복으로 780쌍을 비교했다. 같은 명령은 완료 기록을 재사용하며, 새 물리 전개를 보존해 다시 만들려면 별도 결과 버전을 사용해야 한다.

대표 캡처의 중간 단계에 도달하지 못한 경우에는 최종 자세를 쓰고 도판·메타데이터에 표시했다. 전체 평균 오차 감소와 주 대상 배관의 평균 오차 악화를 함께 보고한다.

## 파일

- 비교보고서 PDF / DOCX / MD: 결과, 방법, 제한점과 10개 최종 상태 캡처.
- report-images/: 첫 플랜지 누출·metec-se·시드17의 30단계 캡처와 탱크 벤트 최종 2장.
- report-captures/: 실제 관절 자세 NPZ, GLB와 모델 해시·시각·출처.
- report-plates/: 시설별 Go2·G1의 경보·중간·종료 6개 화면 비교 도판 5장.
- report-charts/: 실제 실행 경로의 평면 비교 PNG와 SVG 5종.
- trial-comparison.csv: 잡음 반복별 점·레이저·융합 비교.
- condition-comparison.csv: 누출·바람별 잡음 과반 판정.
- sensor-summary.csv / comparison-summary.json: 종합 수치.
- paired-results-enriched.json: 공통 시각·3차원 거리 평가 추가.
- learning-episode-index.csv / learning-data-schema.json: 1,560개 방식별 에피소드 참조와 실제 보유 항목·누락 항목. 새로운 저수준 정책 학습 완료를 뜻하지 않는다.
- 각 시설/로봇/: 원본 결과, 측정 CSV, 관절 상태 NPZ, 공유 물리 전개, 고정 방식 원시 센서값.
- run-manifest.json / source/: 실행 입력 해시, 재현 경로와 실행·분석·캡처 코드.

ZIP은 보고서·캡처·비교 데이터 검토 묶음이다. 큰 물리 모델·가스장·고정 측정 설계·개별 원시 관절 궤적 전체는 원본 프로젝트 경로에 보존하고 ZIP에는 중복하지 않았다. 재현에는 보존된 v5와 Docker 내부 Unitree 모델·ONNX 정책·GADEN 라이브러리가 필요하다.
'''
(BASE/'README_v6.md').write_text(readme,encoding='utf-8')
for name in ['build_resurvey_v6_report.py','build_resurvey_v6_delivery.py','build_resurvey_v6_plates.py','validate_resurvey_v6_documents.py','audit_resurvey_v6_npz.py']:
 shutil.copyfile(ROOT/name,BASE/'source'/name)
if '--viewer-only' in sys.argv:
 print(json.dumps({'viewer_prepared':True}));raise SystemExit(0)
archive=BASE/'5개시설_재측정접근_보고서와캡처_v6.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in BASE.iterdir():
  if p.is_file() and p.suffix in ['.pdf','.docx','.md','.csv','.json','.html','.jpg']:z.write(p,p.relative_to(BASE))
 for folder in ['report-images','report-captures','report-charts','report-plates','models','source']:
  for p in (BASE/folder).rglob('*'):
   if p.is_file():z.write(p,p.relative_to(BASE))
print(json.dumps({'archive_bytes':archive.stat().st_size,'capture_pngs':len(list((BASE/'report-images').glob('*.png'))),'viewer':str(BASE/'index.html')},ensure_ascii=False))
