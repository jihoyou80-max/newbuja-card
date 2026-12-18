# NEW부자 · 부자 디지털 명함 (Vercel 배포용)

유지호 대표님(`index.html`)과 표정화 대표님(`pyo.html`)의 디지털 명함 두 장입니다.
앞면은 명함, 뒷면은 석수·안양동 8개 단지의 최근 1개월 실거래 시세판이며,
**매일 아침 07:30(한국시간)에 GitHub Actions가 국토교통부 실거래가를 받아 자동으로 갱신**합니다.

## 파일 구성

| 파일 | 설명 |
| --- | --- |
| `index.html` | 유지호 대표 명함 (사이트 첫 화면 `/`) |
| `pyo.html` | 표정화 대표 명함 (`/pyo`, `/jeonghwa` 로도 열림) |
| `pay-you.html` | NEW부자부동산(유지호) 계좌이체 안내 (`/pay-you`) |
| `pay-pyo.html` | 부자부동산(표정화) 계좌이체 안내 (`/pay-pyo`) |
| `portrait.jpg`, `portrait-pyo.jpg` | 명함 앞면 증명사진 |
| `og.jpg`, `og-pyo.jpg` | 카카오톡·문자로 링크를 보낼 때 뜨는 미리보기 이미지 (1200×630) |
| `favicon.svg` | 브라우저 탭 아이콘 |
| `vercel.json` | 주소 정리(`cleanUrls`: `/pyo`, `/pay-you`, `/pay-pyo`), 별칭(`/jeonghwa`, `/card`)과 캐시 설정 |
| `data/prices.json` | **시세판의 단일 원본 데이터** (아래 설명) |
| `scripts/update_prices.py` | 이 데이터로 명함 HTML을 다시 그리고, 국토부 API로 데이터를 갱신하는 스크립트 |
| `.github/workflows/daily-update.yml` | 매일 07:30 자동 갱신 워크플로우 |

## 1) GitHub에 올리기

1. GitHub에서 새 저장소(Public 권장)를 만듭니다. 예: `newbuja-card`
2. **Add file → Upload files** 로 이 폴더 안의 파일을 전부 끌어다 놓고 **Commit changes**.

> ⚠️ GitHub 웹 화면의 끌어다 놓기 업로드는 **`.github` 처럼 점(.)으로 시작하는 폴더를 건너뜁니다.**
> 그래서 워크플로우 파일은 업로드 후에 따로 만들어 주세요.
> **Add file → Create new file** → 파일 이름 칸에 `.github/workflows/daily-update.yml` 을 그대로 입력하고,
> 이 폴더의 같은 경로 파일 내용을 붙여 넣은 뒤 커밋하면 됩니다. (GitHub Desktop 앱을 쓰면 폴더째 올라갑니다.)

## 2) Vercel에 배포

1. https://vercel.com → **Add New → Project → Import Git Repository** 에서 방금 만든 저장소 선택
2. Framework Preset: **Other**, Build Command·Output Directory: 비워 두고 **Deploy**
3. 배포되면 `https://<프로젝트이름>.vercel.app` 주소가 생깁니다.
   - 유지호 대표 명함: `https://<프로젝트이름>.vercel.app/`
   - 표정화 대표 명함: `https://<프로젝트이름>.vercel.app/pyo`
   - 유지호 계좌 안내: `https://<프로젝트이름>.vercel.app/pay-you`
   - 표정화 계좌 안내: `https://<프로젝트이름>.vercel.app/pay-pyo`

배포 후 `index.html`·`pyo.html` 의 `og:image` 값을 `https://<프로젝트이름>.vercel.app/og.jpg` 처럼
**전체 주소**로 바꿔 두면 카카오톡 미리보기 그림이 확실히 뜹니다. (지금은 상대 경로라 일부 앱에서만 뜹니다.)

## 3) 매일 자동 갱신이 실제로 값을 바꾸려면 (국토부 API 키)

지금 상태로도 사이트는 정상 동작하고, 워크플로우도 매일 실행되지만
**국토부 API 키가 없으면 기존 시세를 그대로 유지**합니다(멈추지 않고 조용히 종료).

1. https://www.data.go.kr 에서 **국토교통부_아파트 매매 실거래가 자료**와
   **국토교통부_아파트 전월세 실거래가 자료**를 활용신청(자동 승인, 무료)
2. 마이페이지 → 인증키(일반 인증키 **Decoding** 값) 복사
3. GitHub 저장소 → **Settings → Secrets and variables → Actions → New repository secret**
   이름 `MOLIT_API_KEY`, 값에 붙여 넣기
4. Actions 탭 → **시세판 매일 자동 갱신** → **Run workflow** 로 한 번 시험 실행

키를 넣은 뒤 단지 이름이 안 맞아 특정 단지가 갱신되지 않으면, Actions 로그에
`oo: 새 거래 없음(기존 값 유지)` 로 표시됩니다. 그때는 아래처럼 실제 단지 이름을 확인해
`scripts/update_prices.py` 의 `COMPLEXES` 별칭(aliases)을 고쳐 주세요.

```bash
MOLIT_API_KEY=발급받은키 python3 scripts/update_prices.py --probe 202612
```

## 4) 시세를 손으로 고치고 싶을 때

시세의 원본은 `data/prices.json` 하나입니다. 이 파일만 고치면 두 명함에 똑같이 반영됩니다.

```bash
python3 scripts/update_prices.py --render   # prices.json → index.html, pyo.html
python3 scripts/update_prices.py --check    # 명함과 데이터가 어긋났는지 검사
```

- `label`(평형)과 `spec`(전용면적·타입 표기·세대수)은 **사람이 관리하는 칸**이라 스크립트가 건드리지 않습니다.
- 자동으로 바뀌는 칸: `sale`·`jeon`(거래 목록), `sale_prev`·`jeon_prev`(직전 거래),
  `win`(표시 기간), 그리고 문서 상단 `as_of`(조회 기준일)와 `period`(최근 1개월 구간).
- 피클의 07:30 예약 작업(미니앱용 `work/bizcard/index.html` 갱신)을 쓰는 경우에도,
  이 저장소의 `data/prices.json` 만 같은 내용으로 고친 뒤 `--render` 로 반영하면 두 곳이 어긋나지 않습니다.

## 5) 안전장치

- API 키가 없거나, 응답이 오류·형식 변경이거나, 갱신된 단지가 4곳 미만이거나,
  거래 건수가 직전보다 40% 넘게 줄면 **파일을 쓰지 않고 기존 데이터를 유지**합니다.
- 워크플로우는 반영 후 `--check` 로 명함과 데이터가 일치하는지 검사하고 나서 커밋합니다.
