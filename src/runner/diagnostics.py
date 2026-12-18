"""스크립트 실패 원인 분석

GUI 로그에는 Python traceback의 '어디서'만 보이고 '왜'는 Appium 서버 로그에만 있는 경우가 많다.
이 모듈은 (1) 실패 원인 한 줄 요약, (2) 알려진 오류에 대한 해결 안내(OS별 차이 포함),
(3) 이번 실행 중 Appium 서버 로그를 화면에 보여주기 위한 리포트를 만든다.
"""
import re
import sys

from src.device.ios_config import explain_wda_error

# traceback 마지막 부분의 예외 줄 (예: selenium.common.exceptions.WebDriverException: Message: ...)
_EXCEPTION_LINE_RE = re.compile(r'^\s*(?:[A-Za-z_][\w]*\.)*[A-Za-z_]\w*(?:Exception|Error|Timeout)\s*:\s*\S')

# 세션(Appium 연결) 생성 단계의 실패로 보이는 흔적
_SESSION_ERROR_RE = re.compile(
    r'NEW_SESSION|start_session|SessionNotCreated|new session could not be created|'
    r'MaxRetryError|NewConnectionError|webdriver\.Remote\(|Unable to launch WebDriverAgent|'
    r'Original error',
    re.IGNORECASE,
)

_FAILURE_MARKERS = ('❌ 스크립트가 오류로 종료', '❌ 스크립트 실행 오류')


def is_failure_log(messages):
    """수집한 로그에서 스크립트가 실패로 끝났는지"""
    return any(str(m).startswith(_FAILURE_MARKERS) for m in messages)


def looks_like_session_error(text):
    return bool(_SESSION_ERROR_RE.search(text or ''))


def last_exception_line(text, max_chars=300):
    """로그 텍스트에서 마지막 예외 줄을 찾아 돌려준다. 없으면 None."""
    for line in reversed((text or '').splitlines()):
        if _EXCEPTION_LINE_RE.match(line):
            line = line.strip()
            return line if len(line) <= max_chars else line[:max_chars] + ' …'
    return None


# --------------------------------------------------------------------------
# 해결 안내 (os_name: 'win32' | 'darwin' | 'linux' — 테스트에서 바꿔 끼울 수 있도록 인자로 받음)
# --------------------------------------------------------------------------
def _port_check_hint(os_name):
    return ("cmd에서 'netstat -ano | findstr 4723'" if os_name == 'win32'
            else "터미널에서 'lsof -i :4723'") + " 로 4723 포트를 쓰는 다른 프로그램이 있는지 확인"


def _hint_connection_refused(os_name):
    text = ("Appium 서버에 연결하지 못했습니다. 로그에 '✅ Appium 서버 준비 완료'가 표시됐는지 확인하고, "
            f"{_port_check_hint(os_name)}해주세요.")
    if os_name == 'win32':
        text += " 보안 프로그램/Windows 방화벽이 로컬 연결(localhost)을 막는 경우도 있습니다."
    return text


def _hint_no_device(os_name):
    text = ("단말을 찾지 못했습니다. 단말의 'USB 디버깅 허용' 팝업을 확인하고, USB 케이블(충전 전용 케이블 X)을 "
            "다시 연결해주세요. 그래도 안 되면 GUI의 '디바이스 연결'로 연결 상태를 먼저 확인해보세요.")
    if os_name == 'win32':
        text += (" Windows에서 Privacy-i가 설치되어 있다면 장치 관리자의 'SAMSUNG Android ADB Interface'를 "
                 "사용 안 함 → 사용으로 두어 번 전환해보세요.")
    return text


def _hint_android_home(os_name):
    if os_name == 'win32':
        return ("Android SDK 경로(ANDROID_HOME)를 찾지 못했습니다. 포터블 버전은 최초 실행의 자동 설치가 끝났는지 확인하고, "
                "일반 버전은 시스템 환경 변수에 ANDROID_HOME을 등록한 뒤 **프로그램을 완전히 종료했다가 다시 실행**해주세요. "
                "(환경 변수는 이미 켜져 있던 프로그램에는 반영되지 않습니다)")
    return ("Android SDK 경로(ANDROID_HOME)를 찾지 못했습니다. 포터블 버전은 최초 실행의 자동 설치가 끝났는지 확인하고, "
            "일반 버전은 ANDROID_HOME 환경 변수를 설정한 뒤 프로그램을 다시 실행해주세요.")


def _hint_adb_missing(os_name):
    return ("ADB를 찾지 못했습니다. 포터블 버전은 최초 실행의 자동 설치가 끝났는지 확인하고, 일반 버전은 platform-tools가 "
            "PATH에 있는지 확인해주세요. (터미널/cmd에서 'adb version' 실행 확인)")


def _hint_adb_conflict(os_name):
    text = ("PC에 설치된 다른 ADB와 버전이 충돌합니다. 휴대폰 관리 프로그램(예: 삼성 Smart Switch, 제조사 PC 연동 툴)을 종료하고, "
            "터미널/cmd에서 'adb kill-server' 실행 후 다시 시도해주세요.")
    return text


def _hint_install_blocked(os_name):
    return ("단말이 자동화에 필요한 앱 설치(UiAutomator2 서버 등)를 막았습니다. 개발자 옵션에서 'USB를 통한 설치'(또는 "
            "'USB 디버깅(보안 설정)')를 허용하고, 삼성 단말은 설정 > 보안 및 개인정보 보호의 'Auto Blocker(자동 차단)'를 "
            "끈 뒤 다시 시도해주세요.")


def _hint_uia2_not_running(os_name):
    return ("단말에서 UiAutomator2 서버가 시작되지 않았습니다. 단말 화면 잠금을 해제하고 USB를 다시 연결해보세요. "
            "다른 자동화 도구(Appium Inspector 등)가 단말을 쓰고 있다면 종료하고, 그래도 안 되면 단말을 재부팅해주세요.")


def _hint_app_launch(os_name):
    return ("대상 앱을 실행하지 못했습니다. 앱이 단말에 설치되어 있는지, 스크립트의 앱 패키지명과 실제 앱이 같은지 확인해주세요.")


def _hint_driver_missing_android(os_name):
    return ("Appium에 UiAutomator2 드라이버가 설치되어 있지 않습니다. 프로그램을 재시작해 자동 설치를 기다리거나 "
            "터미널에서 'appium driver install uiautomator2' 를 실행해주세요.")


def _hint_read_timeout(os_name):
    return ("Appium의 응답을 기다리다 시간이 초과되었습니다. 첫 실행은 단말 쪽 준비(앱/WDA 설치·빌드)로 오래 걸릴 수 있으니 "
            "단말 화면을 켜 둔 채 같은 설정으로 한 번 더 실행해보세요.")


def _hint_encoding(os_name):
    return ("로그 문자 인코딩 오류입니다. Windows 콘솔 코드페이지(cp949) 문제일 수 있으니, 이 앱(GUI)으로 실행하고 "
            "직접 만든 스크립트에서는 이모지 출력을 피하거나 환경 변수 PYTHONIOENCODING=utf-8 을 설정해주세요.")


# (정규식, 안내 생성 함수) — 위에서부터 먼저 맞는 것을 사용하므로 구체적인 것을 앞에 둔다.
_ANDROID_RULES = [
    (r"Neither ANDROID_HOME nor ANDROID_SDK_ROOT", _hint_android_home),
    (r"adb server version .* doesn't match this client", _hint_adb_conflict),
    (r"Could not find 'adb|spawn adb ENOENT|adb(\.exe)?'? is not recognized", _hint_adb_missing),
    (r"Could not find a connected Android device|device (unauthorized|offline)|device '.*' not found|no devices/emulators found",
     _hint_no_device),
    (r"INSTALL_FAILED|INSTALL_PARSE_FAILED|Failed to install|Installation of .* failed", _hint_install_blocked),
    (r"instrumentation process cannot be initialized|Could not start UiAutomator2|UiAutomator2 server .*(not|never)|"
     r"Failed to (start|launch) (the )?UiAutomator2|Could not proxy command to the remote server|socket hang up",
     _hint_uia2_not_running),
    (r"Cannot start the '[^']*' application|Activity .* does not exist|Unable to launch (the )?app|package .* (is )?not (found|installed)",
     _hint_app_launch),
    (r"Could not find a driver for automationName 'UiAutomator2'", _hint_driver_missing_android),
]

_COMMON_RULES = [
    (r"ECONNREFUSED|Connection refused|Failed to establish a new connection|NewConnectionError|"
     r"Max retries exceeded with url: /session", _hint_connection_refused),
    (r"Read timed out|ReadTimeoutError", _hint_read_timeout),
    (r"UnicodeEncodeError|codec can't encode", _hint_encoding),
]


def explain_error(text, platform_name='android', os_name=None):
    """로그 한 줄(또는 여러 줄)에서 알려진 오류를 찾아 해결 안내를 돌려준다. 없으면 None."""
    if not text:
        return None
    os_name = os_name or sys.platform
    platform_name = (platform_name or 'android').lower()

    if platform_name == 'ios':
        hint = explain_wda_error(text)
        if hint:
            return hint
    else:
        for pattern, make_hint in _ANDROID_RULES:
            if re.search(pattern, text, re.IGNORECASE):
                return make_hint(os_name)

    for pattern, make_hint in _COMMON_RULES:
        if re.search(pattern, text, re.IGNORECASE):
            return make_hint(os_name)
    return None


# --------------------------------------------------------------------------
# 실패 리포트 (GUI 로그 창에 그대로 출력할 줄들)
# --------------------------------------------------------------------------
def build_failure_report(captured_lines, appium_log=None, platform_name='android'):
    """스크립트 실패 시 로그 창에 보여줄 줄 목록을 만든다.

    captured_lines: 스크립트 실행 중 수집한 로그 줄
    appium_log: adb.read_appium_log_since() 결과 (세션 생성 실패일 때만 전달)
    """
    text = '\n'.join(str(l) for l in captured_lines)
    out = []

    summary = last_exception_line(text)
    out.append("🔎 실패 원인 요약" + (f": {summary}" if summary else ": traceback의 마지막 줄을 확인해주세요."))

    if appium_log is None:
        return out

    status = appium_log.get('status')
    path = appium_log.get('path')
    if status == 'ok':
        omitted = appium_log.get('omitted', 0)
        header = "📄 Appium 서버 로그 (이번 실행 중 추가된 부분"
        header += f", 앞쪽 {omitted}줄 생략)" if omitted else ")"
        out.append(header)
        out.extend(f"   {line}" for line in appium_log.get('lines', []))
    elif status == 'no_new_output':
        out.append("📄 이번 실행 중 Appium 로그가 추가되지 않았습니다. Appium을 이 앱이 아닌 곳(직접 연 터미널 등)에서 "
                   "실행 중이라면, 그 창의 로그를 확인해주세요.")
    elif status == 'unreadable':
        out.append("📄 Appium 로그 파일을 읽지 못했습니다. 파일이 다른 프로그램에 잠겨 있지 않은지 확인해주세요.")
    else:
        out.append("📄 이 앱이 시작한 Appium 로그를 찾지 못했습니다. Appium을 직접 실행했다면 그 터미널 창의 로그를 확인해주세요.")

    if path:
        out.append(f"📁 전체 Appium 로그: {path}")
    return out
