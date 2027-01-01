# 재현 범위와 실행 절차

## 검증 수준

| 수준 | 현재 상태 |
|---|---|
| 공개 데이터 파일 무결성·시험 행렬·수치 재집계 | 오프라인 도구 제공, 공개 준비 시 실제 실행 |
| 코드 구문 검사 | 전체 공개 Python 파일 AST 검사 |
| 외부 설치를 참조하는 C++ 어댑터 | 기존 Linux 환경에서 CMake 구성·컴파일·`ctypes` 로드 확인 |
| 원래 환경의 가스·보행 실험 | 기존 v6 실행 이력 보관. 공개 준비 과정에서 재실행하지 않음 |
| 새 컴퓨터에서 전체 780쌍 재실행 | 이번 소스 패키지로 처음부터 실행 완료한 검증은 아직 없음 |
| 실물 로봇·현장 가스 측정 | 미수행 |

## 1. 저장 결과 확인

Python 3.11 이상이면 추가 라이브러리·로봇·Docker 없이 다음을 실행한다.

```bash
python -m pip install .
python scripts/summarize_results.py
python scripts/verify_release.py
python -m unittest discover -s tests -v
```

공개 버전 0.1.0a1은 표준 라이브러리 기반 모듈을 설치하며 물리 엔진을 설치하지 않는다. 소스 폴더 밖에서는 `gas-facility-sim info`, `verify`, `summarize`, `report --output ...`로 설치된 자료를 사용할 수 있다. wheel에는 해시 목록에 있는 공개 소스·합성 자료·고지만 복사되며, DDA·GADEN 실행 라이브러리·로봇 원본·가중치는 들어가지 않는다. API 계약과 독립 예제는 [API_REFERENCE.md](API_REFERENCE.md)에 있다.

확인 도구는 780쌍의 유일성, 누출·비누출 분모, 두 방식의 경보 짝, 원 실험 입력 해시와 공개 파일 해시를 검사한다. 결과 집계 테스트는 별도 내보내기한 조건별 CSV와 대조한다. 이 작업은 원시 물리 실험이 올바른 현실을 표현하는지 검증하는 것은 아니다.

`.gitattributes`는 Windows/Linux 간 줄바꿈 자동 변환을 끄고 보관된 바이트 해시를 유지한다. 5개 대용량 풍장 캐시는 의도적으로 제외했으며 `docs/evidence/omitted-runtime-inputs.json`에서 원래 크기·해시와 재계산 사유를 확인한다.

## 2. 외부 실행 환경 연결

[EXTERNAL_RUNTIME.md](EXTERNAL_RUNTIME.md)의 설치 경계와 경로를 따른다. 이 저장소는 외부 환경을 다운로드하거나 Docker 이미지를 만들어 제공하지 않는다. 필요한 버전·원저장소는 `environment/external-dependencies.json`, 정책별 실제 해시는 `environment/policy-hashes.json`에 있다.

기존 환경에서 관측한 버전은 Python 3.11, MuJoCo 3.3.6, ONNX Runtime 1.24.4이다. `environment/requirements-observed.txt`는 설치 당시 목록이며 해시를 고정한 설치 잠금 파일이 아니다. 이전 전체 Docker 환경에는 이번 연구와 무관한 optional 패키지까지 있었으므로 그대로 설치해야 한다고 가정하지 않는다. OS·베이스 이미지·apt·컴파일러·BLAS·CPU 차이에 따른 재현 차이는 남아 있다.

## 3. 새 작업 폴더에 공개 입력 배치

```bash
python scripts/prepare_local_inputs.py --work work/replay-inputs
```

이 도구는 비어 있는 새 폴더에 5개 시설 입력과 연구 코드를 복사하고, 외부 실행 환경에서 `/data`로 연결할 `datasets.json`을 만든다. 기존 폴더가 비어 있지 않으면 거부한다. 공개된 원본 입력과 보관 결과를 덮어쓰지 않는다. 여기까지는 가스 확산이나 로봇 보행을 계산하지 않는다.

실제 실행 환경에는 프로젝트의 `runtime/mission.py`를 `/app/mission.py`로, `runtime/gaden_bridge.cpp`를 `/opt/bridge/gaden_bridge.cpp`로 배치해야 한다. `research` 코드의 `/data/rotterdam`은 역사적 작업 디렉터리 이름이며 외부 Rotterdam 스캔을 추가하라는 뜻이 아니다.

외부 런타임에서 이 새 폴더를 `/data`로 마운트한 후, **단일 시설·단일 로봇의 pilot부터** 점검한다.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
python /data/rotterdam/review-v3/run_resurvey_v6.py \
  --case gas_pipeline --robot go2 --pilot
```

이는 원 코드의 실행 방법이며 새 환경에서 완료 검증한 one-command 설치는 아니다. v5 점유·체적률·충돌 형상과 고정 과업을 제공하지만 풍장·MuJoCo 이진 모델·측정 설계·물리 순찰·경보 분기는 새로 계산해야 한다. 메모리·실행 시간이 커질 수 있다. 단일 pilot와 해시·경보/센서·접촉 검증을 마친 뒤 전체 실험으로 확대한다.

원 코드의 전체 실행은 다음과 같으나 기본 병렬 실행이므로 처음 설치한 환경에서 곧바로 실행하는 것을 재현 검증으로 대신하지 않는다.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python /data/rotterdam/review-v3/run_resurvey_v6.py
python /data/rotterdam/review-v3/analyze_resurvey_v6.py
```

`validate_resurvey_v6.py`는 전체 원시 결과·상태·이미지·특정 경로의 환경을 요구하는 **원 개발 환경용 검사**다. 공개 묶음에 빠진 원시 파일까지 있다고 가정해 이 스크립트가 통과한다고 주장하지 않는다.

## 보고서와 시각화

`reporting/`의 코드는 이력을 위해 보존했으며 일부는 서로의 소스를 읽거나 기존 `/results/...`와 Word·폰트를 요구한다. 공개 입력 배치만으로 10쪽 DOCX/PDF가 즉시 재생성되는 구조는 아니다. 기존 외부 정책 PDF·폰트를 자동 재반입하지 않는다. 공개용 설명은 README와 `docs/`의 독립 Markdown 문서를 사용한다. 대표 PNG는 보관된 시뮬레이터 자세의 렌더링이며 새로 생성한 화면이 아니다.

## 데이터 및 정책 해석

시험 안에서 측정이 늘면 누출 후보 추정이 달라진다. 이것을 모델 학습으로 표현하지 않는다. v6 정책은 고정되어 있고 공개 준비 중 새 학습도 없었다. 과거 계단 잔차 탐색 소스가 남아 있는 것은 최신 지상 대응 비교의 학습 완료를 의미하지 않는다.

`learning-episode-index.csv`는 원시 기록 파일들의 카탈로그다. 참조하는 1,560개 실행 전체의 원시 데이터는 이번 소스 배포에 포함되지 않는다. 부족한 항목은 `learning-data-schema.json`에 명시했다.
