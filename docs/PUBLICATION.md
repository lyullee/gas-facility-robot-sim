# GitHub 공개 준비

## 게시 대상

이 폴더 `gas-facility-robot-sim`만 독립 저장소로 게시한다. 원래 개발 작업공간, `results`, Docker 데이터 디스크와 `publication-review`는 게시하지 않는다. 공개 대상은 사용자가 지정한 [lyullee/gas-facility-robot-sim](https://github.com/lyullee/gas-facility-robot-sim)이다.

권장 설명:

> Research simulator for quadruped and humanoid gas-facility inspection: procedural facilities, post-alarm resurvey, localization and archived paired evaluation.

권장 topics: `robotics`, `mujoco`, `gas-detection`, `methane`, `quadruped`, `humanoid`, `simulation`, `reproducible-research`.

공개 패키지는 `gas-facility-robot-sim`, import는 `gas_facility_robot_sim`, CLI는 `gas-facility-sim`이다. GitHub alpha 릴리스에는 검토한 순수 Python wheel·소스 배포물·SHA256SUMS를 제공한다. 기본 README는 영문이며 한국어 문서는 `README.ko.md`에 둔다. PyPI나 DOI 게시를 완료한 것으로 표시하지 않는다.

## 배포 경계

이번에는 프로젝트 소스와 합성 입력·결과·대표 PNG만 공개한다. 외부 코드 설치는 링크와 고정 버전으로 안내한다. DDA·GADEN·정책 가중치·로봇 메시 원본·외부 시설 스캔·서버 폰트·실행 이미지의 복사본을 넣지 않는다. **GPL 표시를 지우거나 MIT로 바꾸어 연결부의 의무를 피하는 방식으로 배포하지 않는다.**

공개자의 계정과 비상업적 의도는 확인했지만, 기관·공동 저작권의 존재나 승인 여부는 기술 검사로 판정하지 않는다. 권한 없는 파일을 포함할 수 있다는 가정으로 전체 작업공간을 업로드하지 말고 이 허용 목록 구성만 사용한다.

## 로컬 검토와 게시

```bash
python scripts/verify_release.py
python scripts/check_docs.py
python -m pip install .
python -m unittest discover -s tests -v
git status --short
git diff --cached --stat
```

코드·문서·데이터를 변경했으면 변경 이유를 확인한 후 `python scripts/create_release_manifest.py`로 해시 목록을 갱신하고 검사를 다시 실행한다. 해시 목록은 무결성 도구이며 전자서명이나 저작권 증명서가 아니다.

아래는 빈 원격 저장소를 처음 연결할 때의 명령이다. 이미 연결한 작업 복사본에서는 `git remote -v`로 주소를 확인하고 `remote add`를 반복하지 않는다.

```bash
git add .
git commit -m "Prepare source-only gas-facility robot simulation study"
git remote add origin https://github.com/lyullee/gas-facility-robot-sim.git
git push -u origin main
```

이미 원격이 있으면 덮어쓰지 말고 주소를 먼저 확인한다. 최초 공개에는 Docker 이미지·정책·대용량 원시 파일을 첨부하지 않는다. Git LFS를 사용하더라도 라이선스나 공개 권한이 생기는 것은 아니다. CI는 오프라인 공개 파일 검사와 데이터 집계 테스트만 수행하며 시뮬레이션·학습·다운로드를 실행하지 않는다.

## 다음에 배포 범위를 넓힐 때

외부 정책·메시를 포함하려면 파일별 권리·원고지·변경 이력을 준비한다. 실행 이미지에는 DDA 명시 허가와 모든 전이 의존성·대응 소스·패키지 고지가 필요하다. 보고서 PDF는 포함된 그림·인용·폰트·문서 메타데이터를 확인한다. 현장 자료가 추가되면 업무 보안·시설 식별 정보와 데이터 공개 권한도 새로 검토한다.
