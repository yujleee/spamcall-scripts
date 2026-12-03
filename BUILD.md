# 빌드 안내

이 문서는 프로젝트를 인계받은 개발자가 Windows 또는 macOS용 앱을 다시 빌드할 때 참고하는 안내입니다. PyInstaller는 현재 실행 중인 운영체제용으로 패키징하므로 Windows용 `.exe`는 Windows에서, macOS용 `.app`은 macOS에서 빌드합니다. 한 운영체제에서 다른 운영체제용 실행 파일을 교차 빌드할 수 없습니다.

## 빌드 산출물

두 빌드는 모두 PyInstaller의 **onedir(폴더) 방식**입니다. Windows에서는 `.exe`가 들어 있는 폴더 전체를, macOS에서는 `dist`에 생성된 `.app` 번들 전체를 ZIP으로 배포합니다.

| 종류 | 설정 파일 | Windows 산출물 | macOS 산출물 | 기능 |
| --- | --- | --- | --- | --- |
| 일반 | `Appium Script Runner.spec` | `dist/Appium Script Runner/` (`Appium Script Runner.exe`) | `dist/Appium Script Runner.app/` | PC에 설치된 Node.js, Appium, ADB 사용 |
| 포터블 | `Appium Script Runner Portable.spec` | `dist/Appium Script Runner Portable/` (`Appium Script Runner Portable.exe`) | `dist/Appium Script Runner Portable.app/` | 첫 실행 시 Node.js, Appium, ADB 런타임 설치 |

실행 파일만 따로 꺼내 배포하지 않습니다. macOS의 `.app`은 폴더처럼 보이는 앱 번들이므로 번들 전체를 유지합니다.

## Windows 빌드

1. Windows에 **Python 3.13**을 설치하고 `py -3.13` 명령이 동작하는지 확인합니다. 프로젝트의 고정된 빌드 의존성은 `requirements.txt`에 있습니다.
2. 저장소 루트(이 문서가 있는 폴더)에서 PowerShell을 엽니다.
3. 아래 명령을 실행합니다.

```powershell
# requirements.txt는 UTF-16 LE 인코딩이므로 pip가 읽을 수 있도록 UTF-8 임시 파일로 변환
Get-Content .\requirements.txt -Encoding Unicode | Set-Content .\requirements.build.txt -Encoding utf8
py -3.13 -m pip install -r .\requirements.build.txt
Remove-Item .\requirements.build.txt

# 일반 버전과 포터블 버전을 각각 빌드
py -3.13 -m PyInstaller --clean --noconfirm ".\Appium Script Runner.spec"
py -3.13 -m PyInstaller --clean --noconfirm ".\Appium Script Runner Portable.spec"
```

## macOS 빌드

1. macOS에 **Python 3.13**을 설치하고 `python3.13` 명령이 동작하는지 확인합니다. 빌드 환경에는 Tkinter가 포함된 Python이 필요합니다.
2. 저장소 루트(이 문서가 있는 폴더)에서 터미널을 엽니다.
3. 아래 명령을 실행합니다.

```bash
# 격리된 빌드 환경 생성 및 활성화
python3.13 -m venv .venv-build
source .venv-build/bin/activate

# requirements.txt(UTF-16 LE)를 UTF-8 임시 파일로 변환 후 의존성 설치
iconv -f UTF-16LE -t UTF-8 requirements.txt > requirements.build.txt
python -m pip install -r requirements.build.txt
rm requirements.build.txt

# 일반 버전과 포터블 버전을 각각 빌드
python -m PyInstaller --clean --noconfirm "Appium Script Runner.spec"
python -m PyInstaller --clean --noconfirm "Appium Script Runner Portable.spec"
```

빌드가 끝나면 `dist`에서 두 `.app` 번들을 확인합니다. 릴리스 ZIP에는 각각의 `.app` 번들 전체를 포함합니다. 다운로드한 앱은 서명/공증 여부에 따라 macOS에서 최초 실행 확인이 필요할 수 있습니다. `build` 폴더는 PyInstaller 임시 산출물이며 재빌드 시 `--clean` 옵션으로 정리됩니다.

## 빌드 시 유의사항

- macOS 앱은 빌드한 Mac의 CPU 아키텍처(Apple Silicon 또는 Intel)에 맞춰집니다. 다른 아키텍처도 배포 대상으로 삼는다면 해당 아키텍처 환경에서 별도 빌드하거나 유니버설 앱 패키징 구성을 마련해야 합니다.
- `requirements.txt`를 수정하면 빌드 환경의 설치 패키지도 갱신해야 합니다. Windows와 macOS 각각에서 빌드하고 실행 환경에 맞는 산출물을 확인합니다.

## spec 파일 설명

두 `.spec` 파일은 거의 같은 패키징 구성을 사용하며 이름과 포터블 식별자에서 차이가 납니다.

- `Analysis(['main.py'])`를 시작점으로 앱을 분석하고 `scripts`, `src`, `utils`, `img`를 실행 파일 데이터로 포함합니다. 스크립트 파일은 동적 로딩되므로 별도 데이터로 넣어야 합니다.
- `hiddenimports`에는 동적 import되는 앱 모듈, Tkinter, 표준 라이브러리 모듈을 명시합니다.
- Appium/Selenium과 런타임 의존 패키지는 `collect_all()`로 데이터, 바이너리, 하위 모듈을 수집합니다. 일부 단일 모듈(`typing_extensions`, `socks`, `sockshandler`)은 외부 Python 실행 경로에서 직접 읽히도록 파일로도 포함합니다.
- Windows에서는 현재 Python 설치의 `DLLs` 폴더에서 DLL을 수집하고, `.ico` 아이콘을 적용한 GUI 실행 파일을 `COLLECT`로 폴더 패키징합니다. `console=False`라 콘솔 창은 표시하지 않습니다.
- 일반 spec에는 `portable.flag`가 없습니다. 포터블 spec은 이를 산출물 루트에 포함합니다. 앱은 패키징된 실행 파일 옆의 이 파일을 확인해 포터블 런타임 설치 및 사용 경로를 선택합니다.
- spec에는 macOS용 `.app` 분기도 있지만, Windows 빌드에서는 `sys.platform == 'win32'` 분기가 선택됩니다. OS별 산출물은 각각 해당 OS에서 빌드합니다.

`requirements.txt`를 수정하면 빌드 환경의 설치 패키지도 갱신해야 합니다. spec에서 런타임 패키지 수집 목록이나 동적 import 경로가 바뀌면, 새 빌드에서 해당 모듈과 리소스가 포함되는지 확인해야 합니다.

## 프로젝트 빠르게 파악하기

### 폴더와 파일의 역할

| 경로 | 역할 및 살펴볼 내용 |
| --- | --- |
| `main.py` | 프로그램 진입점. 패키징 실행 시 데이터 경로를 설정하고, 요구 파일 및 실행 환경을 확인한 뒤 GUI를 띄웁니다. |
| `src/gui/` | Tkinter 화면과 사용자 흐름. `app.py`에서 플랫폼 선택, 디바이스 확인, 스크립트 선택·실행, 로그 표시를 연결하고 `dialogs.py`에서 안내 창을 담당합니다. |
| `src/runner/` | 스크립트 목록과 실행 관리. `config.py`의 `SCRIPT_MAPPING`이 파일명, 화면 표시명, 지원 플랫폼을 연결합니다. `executor.py`는 Appium 서버 확인, 자동화 스크립트 실행, 출력 전달 및 중단을 관리합니다. |
| `src/device/` | 디바이스 연결 및 Appium 서버 관리. `adb.py`는 Android ADB 연결과 Appium 서버 생명주기를, `ios.py`는 iOS 연결 정보를 확인합니다. |
| `src/core/` | 환경 구성과 런타임 관리. `environment.py`가 Node.js/Appium/ADB 사용 가능 여부 및 포터블 여부를 판별하고, `runtime.py`가 포터블 도구를 내려받고 설치하는 로직을 가집니다. |
| `scripts/` | 서비스별 Appium 자동화 작업. 실제 앱 UI 조작 코드를 수정할 때 우선 살펴봅니다. `random_korean_words.txt`는 단어 생성용 데이터입니다. |
| `utils/` | 여러 모듈이 공유하는 보조 기능. `util.py`는 Appium UI 요소 탐색·클릭 도우미, `safe_print.py`는 로그 출력, `font.py`는 로그 글꼴 설정을 제공합니다. |
| `img/` | 앱 아이콘과 이미지 리소스. Windows 빌드는 `icon.ico`, macOS 빌드는 `icon.icns`를 사용합니다. |
| `docs/` | 사용자를 위한 OS별 실행 안내. `RUN_WINDOWS.md`와 `RUN_MAC.md`를 확인합니다. |
| `Appium Script Runner.spec` | PyInstaller 일반 빌드 설정. |
| `Appium Script Runner Portable.spec` | `portable.flag`를 포함하는 PyInstaller 포터블 빌드 설정. |
| `requirements.txt` | Python 패키지 및 빌드 도구 버전 목록(UTF-16 LE 인코딩). |
| `portable.flag` | 포터블 빌드 식별 파일. 포터블 spec이 실행 파일 데이터로 포함합니다. |

### 앱 실행 흐름

1. `main.py`가 필요한 앱 파일과 실행 환경을 확인하고 `src.gui`를 통해 GUI를 시작합니다. 포터블 빌드면 `portable.flag`를 기준으로 Node.js, Appium, ADB 설치 여부를 확인하고 필요한 런타임 설정을 진행합니다.
2. `src/gui/app.py`가 `src/runner/config.py`에서 현재 플랫폼에 맞는 스크립트 목록을 가져옵니다. Android는 기본 지원이며 iOS 목록에는 매핑에서 iOS를 허용한 스크립트만 나타납니다.
3. 사용자가 연결 확인을 누르면 Android는 `src/device/adb.py`, iOS는 `src/device/ios.py`가 장치 정보를 조회합니다.
4. 실행을 누르면 GUI가 `src/runner/executor.py`에 스크립트 파일명, 장치 정보, 번호/단어 범위 등을 전달합니다. 실행 로그는 GUI에 표시되고 중지 요청은 executor에 전달됩니다.
5. executor는 `scripts/`에서 선택된 Python 자동화 스크립트를 실행합니다. 패키징된 앱에서는 스크립트가 동적으로 실행되므로 외부 Python 인터프리터와 Appium 의존성이 필요합니다. 일반 빌드는 시스템에 준비된 실행 환경을 사용하고, 포터블 빌드는 앱이 설치한 런타임을 우선 사용합니다.

### 기능을 수정할 때 찾아볼 곳

- 서비스 자동화 동작 변경: 해당 파일을 `scripts/`에서 수정합니다.
- 새 스크립트를 GUI에 표시: `scripts/`에 파일을 추가한 뒤 `src/runner/config.py`의 `SCRIPT_MAPPING`에 표시명과 플랫폼을 등록합니다. PyInstaller 빌드에는 `scripts/` 전체가 포함됩니다.
- GUI 동작 변경: `src/gui/app.py` 또는 안내 창을 담당하는 `src/gui/dialogs.py`를 수정합니다.
- 장치 검색 또는 Appium 서버 문제: Android는 `src/device/adb.py`, iOS는 `src/device/ios.py`와 연결 모듈을 확인합니다.
- 포터블 도구 다운로드·설치 문제: `src/core/runtime.py`; 일반/포터블 경로 판별이나 PATH 문제: `src/core/environment.py`를 확인합니다.
- 패키징에서 모듈/데이터가 빠지는 문제: 두 `.spec`의 `datas`, `hiddenimports`, `_runtime_packages`를 확인합니다. 두 빌드에 공통 변경이 필요하면 일반 spec과 포터블 spec 양쪽에 반영합니다.
