# 시설·이미지·데이터 출처

## 현재 공개하는 시설

| 식별자 | 구성의 성격 | 파일 |
|---|---|---|
| `gas_pipeline` | DN100급 배관 시험 구간, 플랜지·밸브·지지대·계기·주변 구조물 | `data/facilities/gas_pipeline/` |
| `regulation_metering` | 정압·계량 시험 배치, 평행 배관·설비·제어함 | `data/facilities/regulation_metering/` |
| `tank_storage` | 300bbl형 치수 봉투를 참고한 가상 탱크 3기; 메탄 기체 벤트 | `data/facilities/tank_storage/` |
| `compression_station` | 가상 압축기·드럼·보조 배관 배치 | `data/facilities/compression_station/` |
| `vaporizer_supply` | 가상 핀튜브 기화기·기체 공급 매니폴드 | `data/facilities/vaporizer_supply/` |

기본 형상은 `make_gas_facilities.py`와 `make_facilities.py`의 box/cylinder 등으로 생성하고, `realistic_facilities.py`의 절차적 상세 형상을 `prepare_physical_v5.py`가 물리 입력으로 변환했다. 최종 슬래브 보완은 `fill_slab_joints_v5.py`에 있다. 간단한 노멀·재질·표지·콘크리트 텍스처는 코드에서 생성한다. 외부 현장 스캔을 입력하는 과거 함수들이 코드에 남아 있지만, 공개한 v5 입력의 외부 스캔용 `original` 점유 배열은 모두 0임을 별도로 확인했다.

치수는 공개된 제품 치수·단위 사실 및 가정한 배치를 참고했다. 상용 표준 전문·표·제작사 CAD·상표 이미지가 함께 배포되는 것은 아니다. 대표적인 참고 문헌은 개발 단계 README에 남아 있었으나 이번 패키지는 설계 규격 적합성이나 실제 제작사의 모델임을 주장하지 않는다. 특히 탱크는 실제 LNG 저장탱크 모델이 아니다.

`data/results/run-manifest.json`은 원 실험 당시 입력 해시를 기록한다. `release-manifest.json`은 이번 공개 파일의 해시를 기록한다. 전자는 기록 당시 `/data/rotterdam/...` 경로가 남아 있는 역사적 근거이며, 그 경로가 GitHub에서 다운로드 가능하다는 뜻은 아니다.

## 대표 이미지

- `docs/images/*-facility.png`: 절차적 시설의 보관 렌더링.
- `docs/images/*_go2_final.png`, `*_g1_final.png`: 미리 지정한 시나리오 01, SE 바람, 시드17에서 실제 저장된 시뮬레이터 자세를 바탕으로 만든 대표 이미지. 임의 생성 영상이나 실물 로봇 사진이 아니다.
- `docs/evidence/capture-manifest.json`: 저장 자세 파일 경로·촬영 시각·물리 모델 해시·카메라 정보를 보관한다. 원시 자세 파일과 로봇 모델 원본은 포함하지 않는다.
- `docs/charts/*_routes.png`: 보관된 물리 궤적의 평면 경로 그림.

로봇 외형에는 Unitree의 고정판 모델을 사용했고 BSD 원문을 동봉했다. 프로젝트의 장면 구성과 숫자·주석의 권리는 원 모델의 권리와 분리한다. 현재 패키지에는 외부 음원·동영상이 없다.

## 공개에서 제외한 이력

Galp 스캔과 Rotterdam IFC/스캔·파생 밀집 플랜트는 기존 작업공간에 그대로 보존한다. 현재 5개 시험시설과 출처를 혼합하지 않는다. Galp는 CC BY 4.0 확인 후에도 범위·용량 때문에 제외했다. Rotterdam은 재배포 허가가 명확하지 않아 제외했다. ZIP·FBX·IFC·STL 원본, 정책 가중치, 바이너리 모델, 전체 원시 NPZ/궤적 묶음, 정책 원문 PDF, 기존 보고서 PDF/DOCX, 폰트 파일도 포함하지 않는다.

에피소드 목록의 원시 파일 경로는 학습자료 카탈로그의 일부다. 공개된 1,560행만으로 빠진 원시 관측·행동 데이터를 복원할 수 있다고 주장하지 않는다.
