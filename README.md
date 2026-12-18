# 📞 서비스별 스팸 전화 / 단어 자동 추가 테스트 스크립트 (공유용)

Android / iOS 단말에서 스팸 전화번호 및 차단 단어를 자동으로 추가하는 테스트 자동화 도구입니다.
**최대 등록 한도 팝업 확인을 위한 수동 입력 과정을 생략**하는 것이 목적입니다.

---

## ⚡ 빠른 시작

> 처음 사용하신다면 **포터블 버전**으로 시작하세요. 별도 설치 없이 바로 실행할 수 있습니다.

1. [Releases 페이지](https://github.com/yujleee/spamcall-scripts/releases)에서 **`Appium.Script.Runner.Portable.zip`** 다운로드
2. 압축 해제 (⚠️ **폴더 전체**를 그대로 유지해야 합니다)
3. `Appium Script Runner Portable.exe` 실행 (Mac은 `.app` 실행)
   - 최초 실행 시 Node.js / Appium / ADB를 자동 설치합니다. 인터넷 연결이 필요하며 수 분 걸릴 수 있습니다.
4. 단말을 USB로 연결하고 **USB 디버깅 허용** → GUI에서 **'디바이스 연결'** 클릭
5. 원하는 서비스와 기능을 선택해 실행

실행 중 다른 작업을 하셔도 괜찮습니다. 다만 번호/단어를 순차 입력하는 방식이라 **시간이 오래 걸립니다.** (소요 시간은 아래 참고)

> 연결이 안 되거나 실행이 안 된다면 → [❓ 안 될 때](#-안-될-때)

---

## 🧭 내 환경에 맞는 가이드 찾기

| 내 환경 | 사용할 버전 | 상세 가이드 |
| --- | --- | --- |
| Windows + Android | 포터블 버전 | [RUN_WINDOWS.md](https://github.com/yujleee/spamcall-scripts/blob/main/docs/RUN_WINDOWS.md) |
| macOS + Android | 포터블 버전 | [RUN_MAC.md](https://github.com/yujleee/spamcall-scripts/blob/main/docs/RUN_MAC.md) |
| macOS + iOS | 포터블 또는 일반 버전 + **Xcode 준비 + iOS 설정 입력** | [RUN_MAC.md](https://github.com/yujleee/spamcall-scripts/blob/main/docs/RUN_MAC.md) · [iOS 사전 준비](#-ios-사전-준비-mac-전용) |
| Node.js / Appium / ADB가 이미 설치됨 | 일반 버전 | [일반 버전 설치 방법](#-일반-버전-개발-환경이-이미-있는-경우) |

> ⚠️ **Windows / macOS** 환경에서 실행 가능하며, **iOS 스크립트는 Mac에서만** 실행할 수 있습니다.

### 버전 비교

| 버전 | 파일명 | 대상 |
| --- | --- | --- |
| **포터블 버전** (권장) | `Appium.Script.Runner.Portable.zip` | Node.js / Appium / ADB 미설치 환경 |
| 일반 버전 | `Appium.Script.Runner.zip` | Node.js / Appium / ADB 설치 완료 환경 |

---

## ✅ 테스트 목적

| 항목 | 테스트 내용 |
| --- | --- |
| 1. 차단 번호 | 번호 최대 등록 후, 최대 개수 도달 팝업 확인 |
| 2. 차단 단어 | 단어 최대 등록 후, 등록 제한 팝업 확인 |

## 🧩 지원 서비스

| 서비스명 | OS | 제공 기능 |
| --- | --- | --- |
| 익시오 | AOS, iOS | 차단할/하지않을 전화 추가, 차단할/하지않을 문자 추가, 인사말 추가 |
| 모바일매니저 | AOS | 스팸 전화 추가, 스팸 문자 추가 |
| 스팸전화알림 | AOS | 스팸 허용할/허용하지 않을 전화 추가 |
| 스팸문자알림 | AOS | 스팸 허용할/허용하지 않을 전화 추가 |

## ⏱️ 예상 소요 시간

자동으로 번호 및 단어를 순차 입력하기 때문에 **스크립트 진행 시간이 적지 않게 소요됩니다.**

| 기능 | 등록 개수 | 예상 소요 시간 |
| --- | --- | --- |
| 스팸 전화번호 추가 | 최대 600개 | 약 50분 |
| 스팸 단어 추가 | 약 200~300개 | 약 30~50분 |
| 스팸 전화번호 추가 | 약 100개 | 약 15분 |

<!-- TODO: 서비스별 등록 한도가 다르다면 '서비스' 컬럼을 추가해 구분해 주세요. -->

---

## ❓ 안 될 때

### Windows: 디바이스 연결이 안 돼요

**Privacy-i 프로그램이 설치되어 있다면 adb 연결이 원활하지 않을 수 있습니다.** GUI에서 '디바이스 연결'을 눌러도 연결되지 않으면 아래 순서로 해보세요.

1. 단말을 USB로 연결하고 **디버깅 허용**
2. 제어판 → **장치 관리자** 실행
3. `Android Device` 아래 **SAMSUNG Android ADB Interface** 우클릭 → **디바이스 사용/사용안함**을 두어 번 반복
4. cmd 창에서 `adb devices` 입력 → **단말 정보가 표시되면 정상 연결**

### macOS: "확인되지 않은 개발자" 경고가 떠요

`.app`이 정식 Apple Developer 서명/공증 없이 배포되기 때문에, 브라우저로 다운로드하면 macOS가 격리(quarantine) 속성을 붙여 더블클릭 시 열리지 않을 수 있습니다. 아래 중 하나로 해결하세요.

- **우클릭(또는 Control+클릭) → 열기** 선택 후, 경고 창에서 다시 **열기** (최초 1회만 필요)
- 또는 터미널에서 격리 속성 제거:

  ```bash
  xattr -cr "Appium Script Runner.app"
  ```

### 실행했는데 아무 반응이 없어요

`.exe` 파일만 따로 꺼내서 실행하면 동작하지 않습니다. 압축을 푼 **폴더 전체**를 유지한 채로 폴더 안의 `.exe`를 실행해 주세요.

---

## 🍎 iOS 사전 준비 (Mac 전용)

iOS 스크립트는 Mac에서만 실행할 수 있습니다. WDA(WebDriverAgent)는 프로그램이 자동으로 실행하므로, 아래 **최초 1회 준비**와 **iOS 설정 입력**만 하면 됩니다.

**최초 1회 준비**

- Xcode 설치 후 Apple ID 로그인 (Xcode > Settings > Accounts)
- iPhone 개발자 모드 켜기, USB 연결 후 "이 컴퓨터를 신뢰" 선택

**프로그램에서 설정**

- iOS 선택 → **⚙️ iOS 설정**에서 WDA 실행 방식을 고르고 입력 → 저장
  - **자동 빌드**: Team ID, 서명 ID, WDA 번들 ID 입력
  - **설치된 WDA 사용**: 이미 단말에 설치된 WDA를 빌드 없이 실행 (번들 ID만 입력, iOS 17+)
- 입력 방법과 **사전 점검** 기능은 [RUN_MAC.md](https://github.com/yujleee/spamcall-scripts/blob/main/docs/RUN_MAC.md#-ios-실행)를 참고하세요.

> ℹ️ iOS 설정을 입력하지 않으면 기존 방식(Xcode에서 Product > Test로 WDA를 미리 실행)으로 동작합니다.
>
> ℹ️ 포터블 버전의 Node.js / Appium / ADB 자동 설치는 Android 환경 기준이며, Mac에서는 앱 시작 시 XCUITest 드라이버 설치도 함께 시도합니다.

---

## 🛠 일반 버전 (개발 환경이 이미 있는 경우)

<details>
<summary>펼쳐서 보기</summary>

아래 항목이 모두 설치 및 환경변수 설정이 완료되어 있어야 합니다.

- JDK
- Android Studio (`JAVA_HOME`, `ANDROID_HOME` 환경변수 설정)
- [Node.js](https://nodejs.org/)

**Appium 설치** (터미널/cmd를 관리자 모드로 실행)

```bash
npm install -g appium
```

설치 후 환경이 올바르게 설정되었는지 확인합니다.

```bash
npm install -g appium-doctor
appium-doctor
```

❌ 표시가 뜨는 항목이 있다면 해결한 뒤 다시 실행하세요.

준비가 끝나면:

1. `Appium.Script.Runner.zip` 다운로드 후 압축 해제
2. `Appium Script Runner` 폴더 안의 `Appium Script Runner.exe` 실행 (Mac은 `.app` 선택)

> ⚠️ `.exe` 파일만 따로 꺼내서 실행하면 동작하지 않습니다. 반드시 **폴더 전체**를 유지한 채로 실행해야 합니다.

</details>
