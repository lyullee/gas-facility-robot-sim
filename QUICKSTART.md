# Quick start / 빠른 시작

Python 3.11 이상에서 저장 결과를 확인하는 경로다. 이 명령에는 추가 패키지·가스 엔진·정책 가중치가 필요하지 않으며 새 물리 실험은 실행하지 않는다.

```bash
git clone https://github.com/lyullee/gas-facility-robot-sim.git
cd gas-facility-robot-sim
python scripts/summarize_results.py
python scripts/verify_release.py
python -m unittest discover -s tests -v
```

Windows에서 Python 명령이 Microsoft Store 별칭으로만 연결되어 있다면 실제 Python 3.11 이상을 설치한 후 해당 인터프리터로 실행한다. Linux/macOS에서는 설치에 따라 `python3`를 사용할 수 있다.

| 먼저 확인할 항목 | 위치 |
|---|---|
| 780쌍·720쌍·1,560개 목록의 의미 | [시험 방법](docs/METHODS.md) |
| 시설·로봇별 오차와 검지·접근 결과 | [결과 해석](docs/RESULTS.md) |
| 시설 형상·대표 누출 위치 | `data/facilities/<facility>/` |
| 스프레드시트로 읽을 비교표 | `data/results/condition-comparison.csv`, `trial-comparison.csv` |
| 실제 저장 자세의 대표 캡처 | `docs/images/` |
| 외부 설치를 연결해 새 물리 실험 준비 | [외부 연결](docs/EXTERNAL_RUNTIME.md), [재현 범위](docs/REPRODUCIBILITY.md) |

전체 원시 궤적과 외부 GADEN/DDA·로봇 모델·보행 정책은 포함하지 않는다. 새 컴퓨터에서 전체 물리 실험을 재현한 검증과 실물 로봇 검증은 별도 과제다.
