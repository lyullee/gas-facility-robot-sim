# 사용 설명서

## 1. 사용 경로 선택

| 하고 싶은 일 | 필요한 것 | 시작점 |
|---|---|---|
| 보관된 결과·그림 확인 | 이 저장소 | [결과 해석](RESULTS.md), `docs/images/`, `data/results/` |
| 수치 재집계·파일 검증 | Python 3.11 이상 | [빠른 시작](../QUICKSTART.md) |
| 새 조건으로 보행·가스 계산 | 별도 설치한 외부 런타임·정책·모델 | [외부 연결](EXTERNAL_RUNTIME.md), [재현](REPRODUCIBILITY.md) |

## 2. 저장 결과 읽기

`condition-comparison.csv`는 시설·로봇·누출·바람·센서 채널별 조건 비교다. 검지는 잡음 시드 3회 중 2회 이상의 과반 기준이다. `trial-comparison.csv`는 방식과 센서 채널별 개별 실행 결과다. 같은 시험이 여러 채널에 나타나므로 CSV 행 수를 독립 시험 수로 세지 않는다.

`paired-results-enriched.json`에서 같은 행의 `fixed`와 `adaptive`가 두 대응 방식이다. `status`는 종료 사유이며 `approach_station_confirmed`는 정한 재측정·관측지점 확인 절차를 마친 경우다. 실제 누출원 근접 여부는 별도 3D 거리 판정으로 읽는다.

`location_error_m`는 추정 누출 위치와 정답 위치의 거리다. 미검지의 `null`을 0m로 치환하지 않는다. 전체 평균과 배관별 결과, 방식별 종료 시점과 동일 측정시각 비교를 구분한다. 모든 세부 항목은 [시험 방법](METHODS.md)에 정의했다.

## 3. 시설 입력 확인

`data/facilities/<facility>/facility.glb`는 절차적 시각 형상, `collision.xml`은 충돌 형상, `run/occupancy-v3.npz`와 `volume-fraction.npz`는 가스/풍장 계산 입력이다. `leak-candidates.json`은 추정 후보, `run/selected-sources.json`은 시험에 지정한 대표 누출 12곳이다. 길이는 m를 기준으로 한다.

이 입력은 실측 시설 도면이 아니며 위험구역 설계·설비 인증을 위한 치수 자료로 사용하지 않는다. 시설별 차이와 출처는 [자산 출처](ASSET_PROVENANCE.md)에 있다.

## 4. 새 계산 준비

```bash
python scripts/prepare_local_inputs.py --work work/replay-inputs
```

비어 있는 새 폴더에 복사하며 기존 결과를 덮어쓰지 않는다. 여기까지는 새 물리 계산이 아니다. 외부 런타임의 경로·정책 해시를 맞추고 단일 시설·로봇 pilot부터 실행한다. 상세 명령과 아직 검증하지 않은 환경은 [재현 범위](REPRODUCIBILITY.md)에 표시했다.

## 5. 수정과 공유

입력을 바꾸면 원 프로토콜 결과와 새 실험을 별도 폴더·실행 식별자로 구분한다. 공개 파일 변경 후에는 해시 목록을 갱신하고 검사를 다시 실행한다. 새 외부 모델·가중치·원시 자료를 단순히 복사해 넣지 말고 해당 권리와 고지를 확인한다. 버그 보고 시 커밋, Python 버전, 실행 명령, 관련 시설·시나리오와 오류를 남기되 자격증명이나 내부 현장 자료는 올리지 않는다.
