# KStock-Lab 한국 주식 종가베팅 연구 엔진
[키움증권 REST API 설치 및 연결 안내](docs/kiwoom.ko.md)


[4단계 Windows 설치 · 실시간 연동 · 대시보드](docs/live.ko.md)

2026-12-18 전략의 100점 평가틀을 프로그래밍한 오프라인 초기 개발판입니다. 높은 점수만으로 무조건 종목을 선정하지 않으며, 조건을 모두 통과한 연구 후보 1종목 또는 0종목을 반환합니다.

## 실행 (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python examples/make_demo.py data/demo
kstock-lab --data data/demo --as-of 2026-12-18T19:00:00+09:00 --mode demo --output output/demo.json
python -m unittest discover -s tests -v
```

가상환경 활성화가 어려우면 `.venv\Scripts\python.exe -m pip install -e .` 및 `.venv\Scripts\python.exe -m kstock_lab.cli ...`를 사용하십시오.

**예제는 완전히 합성된 가상 종목이며 실제 시장의 기록이 아닙니다.** 결과 JSON에는 8개 항목 점수·근거·결측·제외·대기 사유, 이동평균 및 NXT 스냅샷, 0/1 선정 결과가 담깁니다.

## 연구 원칙
- 19시/19시40분 기준 해당 시각 이전에 가용했던 데이터만 사용합니다.
- 실제 종가/수급/시장 정보는 사용권을 확인한 CSV로 공급해야 합니다. 출처 자체의 검증은 운영자 책임입니다.
- 데이터 누락, 리스크, 거래불가, 동점 등을 이유로 미선정하는 것은 정상 결과입니다.
- 수익률 검증과 실계정 연동 시험은 남아 있습니다. 점수는 상승 확률이 아닙니다.
- `configs/default.yaml`의 세부 수치는 실험용입니다. 검증 결과 없이 투자 기준으로 확정할 수 없습니다.

[데이터 형식](docs/data-contract.md) · [평가 방법](docs/methodology.md) · [개발 계획](docs/roadmap.md)
