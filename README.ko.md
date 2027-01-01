# Gas Facility Robot Inspection Simulator

[English](README.md) · **한국어** · [Python API](docs/API_REFERENCE.md)

공개 패키지 버전 **0.1.0a1**은 Python 모듈 `gas_facility_robot_sim`과 명령 `gas-facility-sim`을 제공합니다. 소스에서 `python -m pip install .`로 설치한 뒤 다른 작업 폴더에서도 자료 분석과 오프라인 HTML 보고서를 사용할 수 있습니다. 설치 패키지에 새 물리 엔진이나 보행 정책이 포함되는 것은 아닙니다.

[![Verify source release](https://github.com/lyullee/gas-facility-robot-sim/actions/workflows/verify.yml/badge.svg)](https://github.com/lyullee/gas-facility-robot-sim/actions/workflows/verify.yml)
[![Code license: GPL-3.0-only](https://img.shields.io/badge/code-GPL--3.0--only-blue.svg)](LICENSE)

Research source and synthetic evaluation results for quadruped and humanoid gas-facility inspection, with an independently installed gas-simulation runtime.

**가스시설에 4족보행로봇·휴머노이드를 도입하기 전, 이동·검지·재측정·의심 설비 접근을 비교하는 연구용 시뮬레이션입니다.**

Maintainer: [Ugwiyeon Lee / lyullee](https://github.com/lyullee)

배관을 주 대상으로 정압·계량, 저장탱크, 압축기, 기화·공급의 5개 가상 시설에서 Unitree Go2와 G1을 비교합니다. MuJoCo 동역학, 기존 ONNX 보행 정책, GADEN 가스 확산, 점 센서와 원격 레이저 메탄 센서(TDLAS)의 이상화 모델을 연결했습니다.

> **현재 배포 범위: 연구 소스·절차적 시설 입력·보관 결과·대표 이미지.** 외부 정책 가중치, 로봇 메시 원본, 외부 시설 스캔, 실행 이미지와 전체 원시 궤적은 포함하지 않습니다. 결과 확인 도구는 Python 표준 라이브러리만으로 실행할 수 있습니다. 전체 물리 실험의 새 환경 재현과 실행 이미지 재배포는 [재현 범위](docs/REPRODUCIBILITY.md)와 [라이선스 검토](docs/LICENSE_AUDIT.md)를 먼저 확인하십시오.

<!-- readme-navigation:start -->
**이 문서에서**

- **기능과 범위** · [구현 범위](#구현-범위) · [저장소 구성](#저장소-구성)
- **설치와 시작** · [바로 확인하기](#바로-확인하기) · [빠른 시작](QUICKSTART.md)
- **검증 근거와 한계** · [보관된 v6 결과](#보관된-v6-결과) · [검증 기록](VALIDATION.md) · [적용 한계](LIMITATIONS.md)
- **라이선스와 인용** · [라이선스·출처](#라이선스출처) · [인용 정보](CITATION.cff)
<!-- readme-navigation:end -->

## 주요 문서

- [문서 안내](docs/README.md): 시스템·사용·실험 조건·출처를 목적별로 찾기
- [시스템 기술 설명](docs/SYSTEM_OVERVIEW.md): 시설·로봇·센서·가스·경로 연결 구조
- [사용 설명서](docs/USER_GUIDE_KO.md): 자료 확인, 결과 읽기, 외부 실행 환경 연결
- [시험 조건](docs/METHODS.md) · [결과 해석](docs/RESULTS.md) · [재현 범위](docs/REPRODUCIBILITY.md)
- [공개 변경 기록](CHANGELOG.md) · [외부 자산 고지](THIRD_PARTY_NOTICES.md)

![가스배관 시설](docs/images/gas_pipeline-facility.png)

## 구현 범위

```mermaid
flowchart LR
  F[절차적으로 생성한 시설 형상] --> M[MuJoCo 이동·충돌]
  P[기존 ONNX 보행 정책] --> M
  F --> W[정상 퍼텐셜 유동 근사]
  W --> G[GADEN 필라멘트 확산]
  M --> S[점 센서·레이저 선적분 측정]
  G --> S
  S --> E[후보 누출 위치 추정]
  E --> R[경보 후 3곳 재측정·관측지점 접근]
  R --> M
  S --> L[기록·대응 비교·평가]
```

| 구분 | 내용 |
|---|---|
| 주요 시설 | 가스배관, 정압·계량, 저장탱크, 압축기, 기화·공급 |
| 로봇 | Go2 4족보행로봇, G1 휴머노이드의 시뮬레이션 모델 |
| 누출 | 시설별 대표 12곳, 메탄 30 g/h; 별도 비누출 조건 |
| 바람 | 고정 벡터 2종: SE `(0.7396, -0.3259)`, NW `(-0.8675, 1.0693)` m/s |
| 비교 방식 | 최대 240초 고정 순찰 / 경보 후 주변 3곳 재측정·의심 설비 관측지점 접근 |
| 반복 | 센서 잡음 시드 17·43·89; 독립 난류 반복과 구분 |
| 보행 학습 | 최신 v6 비교에서는 신규 학습 없음. 기존 정책 가중치 고정 |
| 시험 범위 | 지상 이동. 최신 결과에 계단·사다리 등반 검증은 포함하지 않음 |

`rotterdam`이라는 과거 작업 폴더명이 일부 코드와 경로에 남아 있지만, **공개된 5개 시설 입력은 외부 Rotterdam 스캔의 공개본이 아닙니다.** 시설 생성 코드, 충돌 XML과 입력 해시를 함께 제공합니다. 밀집 플랜트와 Galp 예비 사례는 최신 비교 대상에서 제외했습니다.

## 보관된 v6 결과

| 지표 | 결과 | 읽는 방법 |
|---|---:|---|
| 환경 조건 | 130종 | 누출 120종 + 비누출 10종 |
| 대응 비교 | 780쌍 | 환경 130 × 로봇 2 × 잡음 시드 3; 한 쌍에 두 방식 포함 |
| 누출 비교 | 720쌍 | 누출 120 × 로봇 2 × 시드 3 |
| 융합 검지 | 224/240 조건 | 누출 120 × 로봇 2, 시드 3회 중 2회 이상 검지. 두 방식 동일 |
| 재측정·관측지점 접근·확인 완료 | 632/720회 | 재측정 3곳 + 관측지점 도착 + 5초 확인 |
| 위 절차 및 실제 누출원 근접 | 441/720회 | 최종 센서–정답 누출원 3D 거리가 1.5m 이내 |
| 비누출 오경보 | 각 방식 0/60회 | 이 가상 시험에 한함; 현장 오경보율 추정치가 아님 |
| 에피소드 목록 | 1,560개 | 780쌍 × 2방식의 실행 기록 목록; 독립 환경 수가 아님 |

경보 전 경로·신호를 공유하므로 두 방식의 **최초 융합 검지 수는 설계상 같습니다.** 재측정은 경보 이후의 위치 추정과 접근을 평가하는 기능입니다. 전체 평균 위치 오차가 줄어도 배관 사례는 Go2 `0.325 → 0.506m`, G1 `0.267 → 0.460m`로 증가했습니다. 종료 시각이 다른 비교와 동일 측정시각 비교를 구분한 상세 결과는 [RESULTS.md](docs/RESULTS.md)에 있습니다.

| Go2 — 배관 최종 저장 자세 | G1 — 배관 최종 저장 자세 |
|---|---|
| ![Go2](docs/images/gas_pipeline_go2_final.png) | ![G1](docs/images/gas_pipeline_g1_final.png) |

이미지는 미리 정한 시나리오 01·SE 바람·시드 17의 저장 자세입니다. 전체 결과를 대표하는 성공률 그림으로 해석하지 않습니다. Unitree 모델 출처·라이선스는 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)에 표시했습니다.

## 바로 확인하기

Python 3.11 이상, 추가 패키지 설치 없이:

```bash
python scripts/summarize_results.py
python scripts/verify_release.py
python -m unittest discover -s tests -v
```

이 명령은 저장 결과를 다시 집계하고 공개 파일의 해시·실험 행렬·반입 금지 파일을 확인합니다. **새 물리 시뮬레이션을 실행하지 않습니다.** 새 물리 계산 절차와 미검증 항목은 [REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md)에 있습니다.

설치한 모듈은 다음과 같이 독립적으로 호출합니다.

```bash
python -m pip install .
gas-facility-sim info
gas-facility-sim verify
gas-facility-sim summarize
gas-facility-sim report --output work/inspection-report.html
```

```python
from gas_facility_robot_sim import load_trials, summarize_trials
result = summarize_trials(load_trials())
print(result['paired_comparisons'])  # 780
```

## 저장소 구성

```text
runtime/       초기 배관 실행기, 센서 모델, GADEN C++ 연결 소스
research/      v3~v6 연구 코드와 원인 분석·경로 보완·평가 스크립트
reporting/     기존 보고서 생성 코드 (과거 경로·입력 의존성 유지)
data/facilities/  5개 절차적 시설, 충돌·격자·누출 후보·고정 경로 입력
data/results/     v6 비교 결과, 프로토콜, 에피소드 목록, 실행 이력
docs/          시스템 설명, 결과 해석, 재현 범위, 자산·라이선스 검토
environment/   관측한 패키지 버전, 정책 해시, 외부 의존성 참조
scripts/       저장 결과 확인 및 로컬 입력 배치 도구
tests/         결과 집계의 독립 검증
LICENSES/      필요한 외부 라이선스 고지
```

## 연구 적용 한계

시설은 실제 현장 실측 모델이나 설계 도면이 아닌 가정한 시험 형상입니다. 바람은 정상 퍼텐셜 유동 근사이며 난류·부력·압축성 유동을 검증하지 않았습니다. 센서는 이상화했으며 실제 장비 교정이나 현장 실험으로 검증하지 않았습니다. 위치 추정은 정답 위치를 포함한 유한 후보 목록과 정확한 로봇 위치를 사용합니다. `1.5m`는 시험 판정 기준으로, 안전 접근 거리나 인증 기준이 아닙니다.

검지·접근 결과만으로 실제 위험구역 투입, 방폭 적합성, 계단 보행 또는 현장 안전 성능을 입증하지 않습니다. 현장 도입 사전검토와 후속 실증 설계에 활용하는 연구 자료입니다.

## 라이선스·출처

신규 작성 프로젝트 코드의 공개 구성은 **GPL-3.0-only**, 프로젝트 문서·순수 합성 수치·절차적 시설 자산은 별도 표시가 없는 한 **CC BY 4.0**으로 정리했습니다. 원저작물과 외부 모델을 사용한 이미지에는 해당 권리가 유지되며, 아래 문서가 적용 범위를 정합니다.

- [LICENSE_SCOPE.md](LICENSE_SCOPE.md): 파일별 적용 범위와 저작권 표시
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): 외부 코드·모델·정책·데이터 출처
- [LICENSE_AUDIT.md](docs/LICENSE_AUDIT.md): 확인한 권한, 미해결 사항, 제외한 파일
- [ASSET_PROVENANCE.md](docs/ASSET_PROVENANCE.md): 절차적 시설과 과거 외부 모델의 구분
- [PUBLICATION.md](docs/PUBLICATION.md): GitHub 게시 절차와 배포 범위

라이선스는 비상업적 용도로 제한하지 않습니다. 비상업적 사용 의도와 외부 저작물의 재배포 허가는 별개의 사항입니다. 기관 명의 승인·공동저작권·제3자 권리의 존재는 이 기술 검토만으로 확정하지 않습니다. 이 프로젝트는 Unitree, MAPIR 또는 소속기관의 공식 배포물이 아닙니다.

### English summary

Research source and archived simulation results for pre-deployment evaluation of quadruped and humanoid gas-facility inspection. Five procedural facilities, two fixed wind vectors and twelve methane leak positions compare fixed patrol with post-alarm resurvey and observation-vantage approach. The v6 dataset contains 780 paired comparisons, not 780 independent worlds. No new locomotion policy training was performed for v6. External weights, vendor mesh originals, third-party scans and runnable images are excluded. Full physical replay from a fresh environment has not been verified for this source release.
