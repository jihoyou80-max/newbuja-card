# NEW부자 · 부자 디지털 명함 (Vercel 배포용)

유지호 대표님(`index.html`)과 표정화 대표님(`pyo.html`)의 디지털 명함 두 장입니다.
앞면은 명함, 뒷면은 석수·안양동 8개 단지의 최근 1개월 실거래 시세판이며,
평형마다 **매매 실거래 전체 기간(2006~) 그래프**를 `1년 / 3년 / 전체`로 펼쳐 볼 수 있습니다.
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
| `data/history.json` | **매매 시세 그래프용 전체 기간 실거래** (2006-01~, 2026-12-19 기준 5,220건) |
| `scripts/update_prices.py` | 이 데이터로 명함 HTML을 다시 그리고, 국토부 API로 데이터를 갱신하는 스크립트 |
| `.github/workflows/daily-update.yml` | 매일 07:30 자동 갱신 워크플로우 |

### 계좌이체 안내 페이지의 "내 은행 앱 바로 열기" (8개)

`pay-you.html`·`pay-pyo.html`에는 8개 은행 앱 바로 열기 버튼(2열×4행)이 있습니다.
버튼을 누르면 ① 계좌번호가 자동 복사되고(`계좌번호 복사 완료! 앱에서 붙여넣기 해주세요`) ② OS에 맞는 방식으로 은행 앱을 호출하며
③ 1.6초 안에 앱이 열리지 않으면 스토어 설치를 안내하는 시트가 뜹니다.

| 버튼 | 앱 스킴 (iOS / Android) | Android 패키지 | App Store ID |
| --- | --- | --- | --- |
| 토스뱅크(바로 송금) | `supertoss://send?bank=…&accountNo=…&origin=qr` | `viva.republica.toss` | 839333328 |
| 카카오뱅크 | `kakaobank://` | `com.kakaobank.channel` | 1258016944 |
| 케이뱅크 | `ukbanksmartbank://` | `com.kbankwith.smartbank` | 1178872627 |
| KB스타뱅킹 | `kbbank://` | `com.kbstar.kbbank` | 373742138 |
| 신한 SOL뱅크(신한 슈퍼SOL) | `shinhansol://` | `com.shinhan.sbanking` | 357484932 |
| 우리WON뱅킹 | iOS `NewSmartPib://` / Android `wooribank://` | `com.wooribank.smart.npib` | 1470181651 |
| 하나원큐 | `hanabank-oqf://` (구 앱용 보조 `hanapush://`) | `com.hanabank.oqf` | 6743190232 |
| NH올원뱅크 | `nhallone://` | `com.nonghyup.nhallonebank` | 1641628055 |

- Android는 `intent://…;scheme=…;package=…;S.browser_fallback_url=…` 형식으로 호출합니다. 앱이 없으면 플레이 스토어로 곧바로 튕기지 않고 이 페이지가 `?noapp=은행`으로 다시 열리며 안내 시트를 띄웁니다.
- iOS는 커스텀 스킴을 호출하고, 앱이 없거나 1.6초 안에 페이지가 그대로면 안내 시트를 띄웁니다.
- 카카오톡·인스타그램 등 인앱 브라우저에서는 외부 앱 호출이 막힐 수 있어 감지 시 안내 문구를 표시합니다. 이때도 계좌번호 복사는 동작합니다.
- 스킴·패키지는 PG 개발자센터 앱스킴 목록(토스페이먼츠·KICC·헥토파이낸셜 등), 각 은행 공식 스토어 페이지, 신한은행 앱 랜딩(`nsol.shinhan.com`), Free4QR 은행별 안내(하나원큐 `hanabank-oqf://`, 우리WON뱅킹 `wooribank://`/`NewSmartPib://`)에서 확인했습니다. 앱 업데이트로 스킴이 바뀌면 두 페이지의 `var B = {...}` 한 곳만 고치면 됩니다.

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

## 4-1) 매매 시세 그래프 (1년 / 3년 / 전체)

- 그래프는 **매매 실거래만** 씁니다(전세·월세 없음). 데이터는 `data/history.json` 한 곳이며, `index.html`·`pyo.html`이 이 파일을 불러 그립니다.
- 기록 형식: `[계약일 YYYYMMDD, 거래금액(만원), 전용면적(㎡×100), 층]` — `data/history.json`의 `complexes.{단지코드}` 배열.
- 수집 범위: 국토교통부 아파트 매매 실거래가 공개 자료 **2006-01 ~ 2026-12-19**, 안양시 만안구(41171) 8개 단지 전체 평형 **5,220건**.
  - 해제 신고(`cdealType=O`)와 직거래(`dealingGbn=직거래`)는 뺐습니다(시세 왜곡 방지).
  - 재건축 단지(아르테자이 2023-12~, 두산위브더아티움 2024-06~)는 입주 후 매매부터, 관악역이안은 2010-06부터 기록이 있습니다. 그 이전은 공개된 매매 실거래가 없습니다.
  - **분양권·입주권 전매는 포함하지 않았습니다**(공공데이터포털 분양권 전매 API 추가 활용신청이 필요).
- 카드에 표시되는 배지: 그 평형의 표시 기간(최근 1개월, 12월 거래가 없으면 지난달 전체) 최고가를 그 이전 **역대 최고가와 비교**해 `신고가`(경신) / `전고점 대비 ▲·▼`로 보여 줍니다.
- `--fetch`는 새로 신고된 **매매** 거래를 `data/history.json`에 중복 없이 덧붙입니다(전월·당월 반복 조회해도 같은 기록은 한 번만).
- 그래프를 그리지 못하는 환경(파일을 직접 열었는데 데이터가 없는 경우 등)에서는 배지·그래프 버튼만 숨기고 시세판은 그대로 보입니다.

## 5) 안전장치

- API 키가 없거나, 응답이 오류·형식 변경이거나, 갱신된 단지가 4곳 미만이거나,
  거래 건수가 직전보다 40% 넘게 줄면 **파일을 쓰지 않고 기존 데이터를 유지**합니다.
- 워크플로우는 반영 후 `--check` 로 명함과 데이터가 일치하는지 검사하고 나서 커밋합니다.
