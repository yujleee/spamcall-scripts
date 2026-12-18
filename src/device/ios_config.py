"""iOS WDA(WebDriverAgent) 자동 실행 설정

Appium XCUITest 드라이버는 세션 시작 시 WDA를 직접 빌드해 단말에 설치/실행할 수 있다.
실기기에서는 코드 서명 정보(Team ID 등)가 필요하므로, 사용자가 한 번 입력해 두면
이후에는 Xcode에서 'Product > Test'를 수동으로 누르지 않아도 된다.

설정이 비어 있으면 기존 방식(사용자가 Xcode로 WDA를 미리 실행)으로 동작한다.
설정 파일은 앱 폴더가 아니라 사용자 홈에 저장한다. (.app/exe 번들 안은 쓰기 불가일 수 있고,
Team ID 같은 개인 정보가 배포 폴더에 섞이지 않도록 하기 위함)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from src.core.environment import _get_env_with_full_path

CONFIG_DIR = Path.home() / '.appium_script_runner'
CONFIG_PATH = CONFIG_DIR / 'ios_config.json'

SIGNING_ID_CHOICES = ('Apple Development', 'iPhone Developer', 'Apple Developer')

# WDA 실행 방식
WDA_MODE_BUILD = 'build'              # xcodebuild 로 빌드/설치/실행 (서명 정보 필요)
WDA_MODE_PREINSTALLED = 'preinstalled'  # 이미 단말에 설치된 WDA를 빌드 없이 실행 (usePreinstalledWDA)

# usePreinstalledWDA 는 XCUITest 드라이버 7.4.0 이상에서 지원된다.
PREINSTALLED_MIN_DRIVER = (7, 4, 0)
XCTRUNNER_SUFFIX = '.xctrunner'

DEFAULT_CONFIG = {
    'wdaLaunchMode': WDA_MODE_BUILD,
    'xcodeOrgId': '',
    'xcodeSigningId': 'Apple Development',
    'updatedWDABundleId': '',
    'allowProvisioningDeviceRegistration': True,
    # 프로그램 종료 시 이 프로그램에서 쓴 iOS 단말의 WDA도 함께 종료
    'stopWdaOnExit': True,
}

# WDA 첫 빌드는 오래 걸리므로 Appium 기본값(60초)보다 넉넉하게 둔다.
WDA_LAUNCH_TIMEOUT_MS = 180000


def load_ios_config():
    """저장된 설정을 읽는다. 파일이 없거나 깨져 있으면 기본값을 돌려준다."""
    config = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            for key in DEFAULT_CONFIG:
                if key in saved:
                    config[key] = saved[key]
    except (OSError, ValueError):
        pass
    return config


def save_ios_config(config):
    """설정을 저장한다. 알 수 없는 키는 버리고, 문자열 값은 공백을 정리한다."""
    clean = dict(DEFAULT_CONFIG)
    for key in DEFAULT_CONFIG:
        if key not in config:
            continue
        value = config[key]
        clean[key] = value.strip() if isinstance(value, str) else value
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(clean, f, ensure_ascii=False, indent=2)
    return clean


def normalize_wda_bundle_id(bundle_id):
    """단말에 설치된 러너 앱 ID(`...xctrunner`)가 들어와도 Appium에 넘길 기본 ID로 정리한다.

    Appium은 usePreinstalledWDA 사용 시 `.xctrunner` 접미사를 자동으로 붙이므로 빼고 넘겨야 한다.
    """
    bundle_id = (bundle_id or '').strip()
    if bundle_id.endswith(XCTRUNNER_SUFFIX):
        bundle_id = bundle_id[:-len(XCTRUNNER_SUFFIX)]
    return bundle_id


def get_wda_mode(config=None):
    config = config if config is not None else load_ios_config()
    mode = config.get('wdaLaunchMode')
    return mode if mode in (WDA_MODE_BUILD, WDA_MODE_PREINSTALLED) else WDA_MODE_BUILD


def validate_ios_config(config):
    """입력값 검증. 문제가 있으면 사용자에게 보여줄 메시지 리스트를 반환한다."""
    problems = []
    mode = get_wda_mode(config)
    team_id = (config.get('xcodeOrgId') or '').strip()
    bundle_id = normalize_wda_bundle_id(config.get('updatedWDABundleId'))

    # 자동 빌드에서만 서명 정보(Team ID/서명 ID)가 필요하다. 설치된 WDA를 쓰면 빌드가 없으므로 불필요.
    if mode == WDA_MODE_BUILD:
        if not team_id:
            problems.append("Team ID를 입력해주세요. (영문 대문자/숫자 10자리)")
        elif not re.fullmatch(r'[A-Z0-9]{10}', team_id):
            problems.append("Team ID는 영문 대문자/숫자 10자리여야 합니다. 예) ABCDE12345")
        if not (config.get('xcodeSigningId') or '').strip():
            problems.append("서명 ID를 선택해주세요. (보통 Apple Development)")

    if not bundle_id:
        problems.append("WDA 번들 ID를 입력해주세요. 예) com.내이름.WebDriverAgentRunner"
                        if mode == WDA_MODE_BUILD else
                        "단말에 설치된 WDA의 번들 ID를 입력해주세요. ('설치된 WDA 찾기'로 확인할 수 있습니다)")
    elif not re.fullmatch(r'[A-Za-z0-9]([A-Za-z0-9.\-]*[A-Za-z0-9])?', bundle_id) or '.' not in bundle_id:
        problems.append("WDA 번들 ID 형식이 올바르지 않습니다. 영문/숫자/점(.)/하이픈(-)만 사용하고, 점으로 구분해주세요.")
    return problems


def is_wda_auto_configured(config=None):
    """WDA 자동 실행에 필요한 최소 설정이 입력되어 있는지"""
    config = config if config is not None else load_ios_config()
    bundle_id = normalize_wda_bundle_id(config.get('updatedWDABundleId'))
    if get_wda_mode(config) == WDA_MODE_PREINSTALLED:
        return bool(bundle_id)
    return bool((config.get('xcodeOrgId') or '').strip() and bundle_id)


def build_wda_capabilities(config=None):
    """Appium capability로 넘길 WDA 자동 실행 설정. 미설정이면 빈 dict(=기존 수동 방식)."""
    config = config if config is not None else load_ios_config()
    if not is_wda_auto_configured(config):
        return {}
    bundle_id = normalize_wda_bundle_id(config.get('updatedWDABundleId'))

    if get_wda_mode(config) == WDA_MODE_PREINSTALLED:
        # 빌드(xcodebuild) 없이, 단말에 이미 설치된 WDA를 바로 실행한다.
        return {
            'appium:usePreinstalledWDA': True,
            'appium:updatedWDABundleId': bundle_id,
            'appium:wdaLaunchTimeout': WDA_LAUNCH_TIMEOUT_MS,
        }

    caps = {
        'appium:xcodeOrgId': config['xcodeOrgId'].strip(),
        'appium:xcodeSigningId': (config.get('xcodeSigningId') or 'Apple Development').strip(),
        'appium:updatedWDABundleId': bundle_id,
        'appium:wdaLaunchTimeout': WDA_LAUNCH_TIMEOUT_MS,
        # 실패 시 원인(xcodebuild 출력)을 Appium 로그에서 볼 수 있도록 한다.
        'appium:showXcodeLog': True,
    }
    if config.get('allowProvisioningDeviceRegistration', True):
        caps['appium:allowProvisioningDeviceRegistration'] = True
    return caps


def describe_wda_mode(config=None):
    """GUI 상태 표시용 한 줄 설명"""
    config = config if config is not None else load_ios_config()
    if not is_wda_auto_configured(config):
        return None
    return ('설치된 WDA 사용 (빌드 없음)' if get_wda_mode(config) == WDA_MODE_PREINSTALLED
            else '자동 빌드 (xcodebuild)')


# --------------------------------------------------------------------------
# 단말에 설치된 WDA 찾기 (xcrun devicectl, iOS 17+)
# --------------------------------------------------------------------------
def _collect_bundle_ids(node, found):
    """devicectl JSON 출력에서 bundleIdentifier 값을 재귀적으로 모은다. (출력 구조 변화에 견디도록)"""
    if isinstance(node, dict):
        for key, value in node.items():
            if key.lower() == 'bundleidentifier' and isinstance(value, str):
                found.append(value)
            else:
                _collect_bundle_ids(value, found)
    elif isinstance(node, list):
        for item in node:
            _collect_bundle_ids(item, found)


def parse_installed_wda_bundle_ids(devicectl_json):
    """devicectl 앱 목록 JSON(문자열)에서 WDA 러너로 보이는 번들 ID를 골라낸다."""
    try:
        data = json.loads(devicectl_json)
    except (TypeError, ValueError):
        return []
    ids = []
    _collect_bundle_ids(data, ids)
    result = []
    for bundle_id in ids:
        lowered = bundle_id.lower()
        if lowered.endswith(XCTRUNNER_SUFFIX) or 'webdriveragent' in lowered or 'webdriverrunner' in lowered:
            if bundle_id not in result:
                result.append(bundle_id)
    return result


def find_installed_wda_bundle_ids(udid):
    """연결된 단말에 설치된 WDA 러너 앱의 번들 ID 목록. (Mac 전용, 실패 시 예외)"""
    if sys.platform != 'darwin':
        raise RuntimeError("Mac에서만 확인할 수 있습니다.")
    if not udid:
        raise RuntimeError("연결된 iOS 디바이스가 없습니다. 먼저 '디바이스 연결'을 눌러주세요.")
    import os
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, 'apps.json')
        result = subprocess.run(
            ['xcrun', 'devicectl', 'device', 'info', 'apps', '--device', udid, '--json-output', out_path],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            timeout=90, env=_get_env_with_full_path(),
        )
        if not os.path.exists(out_path):
            detail = (result.stderr or result.stdout or '').strip().splitlines()
            raise RuntimeError("devicectl로 앱 목록을 가져오지 못했습니다. (iOS 17+ / Xcode 15+ 필요)"
                               + (f" 상세: {detail[-1]}" if detail else ''))
        with open(out_path, 'r', encoding='utf-8', errors='replace') as f:
            return parse_installed_wda_bundle_ids(f.read())


# --------------------------------------------------------------------------
# Team ID 후보 감지 (Mac 전용, 실패해도 조용히 빈 리스트)
# --------------------------------------------------------------------------
def parse_team_ids_from_subject(subject_text):
    """openssl x509 -subject 출력에서 OU(=Team ID) 후보를 뽑는다."""
    found = []
    for match in re.finditer(r'OU\s*=\s*([A-Z0-9]{10})\b', subject_text or ''):
        if match.group(1) not in found:
            found.append(match.group(1))
    return found


def detect_team_id_candidates():
    """키체인의 Apple Development 인증서에서 Team ID 후보를 찾는다. (자동 확정하지 않고 '후보'로만 쓴다)"""
    if sys.platform != 'darwin':
        return []
    env = _get_env_with_full_path()
    candidates = []
    try:
        for cert_name in ('Apple Development', 'iPhone Developer'):
            pem = subprocess.run(
                ['security', 'find-certificate', '-a', '-c', cert_name, '-p'],
                capture_output=True, text=True, timeout=15, env=env,
            )
            if pem.returncode != 0 or not pem.stdout.strip():
                continue
            # 여러 인증서가 이어진 PEM을 하나씩 분리
            for block in re.findall(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', pem.stdout, re.S):
                subj = subprocess.run(
                    ['openssl', 'x509', '-noout', '-subject'],
                    input=block, capture_output=True, text=True, timeout=10, env=env,
                )
                for team_id in parse_team_ids_from_subject(subj.stdout):
                    if team_id not in candidates:
                        candidates.append(team_id)
    except (OSError, subprocess.SubprocessError):
        return candidates
    return candidates


# --------------------------------------------------------------------------
# 사전 점검
# --------------------------------------------------------------------------
def _run(cmd, timeout=15):
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding='utf-8', errors='replace',
        timeout=timeout, env=_get_env_with_full_path(),
    )


def _parse_version(version_text):
    try:
        return tuple(int(x) for x in str(version_text).split('-')[0].split('.')[:3])
    except ValueError:
        return None


def check_ios_prerequisites(config=None, xcuitest_installed=None, xcuitest_version=None):
    """iOS 자동 실행 사전 점검.

    반환: [(level, 항목, 안내)] 리스트. level 은 'ok' | 'warn' | 'fail'.
    xcuitest_installed: True/False/None(확인 불가). Appium 조회는 호출한 쪽에서 해서 넘긴다.
    xcuitest_version: 설치된 드라이버 버전 문자열(알 수 있을 때). '설치된 WDA 사용' 방식의 최소 버전 확인에 쓴다.
    """
    config = config if config is not None else load_ios_config()
    results = []

    if sys.platform != 'darwin':
        return [('fail', 'macOS', 'iOS 스크립트는 Mac에서만 실행할 수 있습니다.')]

    # 1) Xcode
    try:
        out = _run(['xcodebuild', '-version'])
        if out.returncode == 0:
            version = (out.stdout.strip().splitlines() or ['Xcode'])[0]
            results.append(('ok', 'Xcode', version))
        else:
            results.append((
                'fail', 'Xcode',
                "Xcode가 선택되어 있지 않습니다. App Store에서 Xcode를 설치한 뒤 "
                "'sudo xcode-select -s /Applications/Xcode.app' 를 실행하세요.",
            ))
    except (FileNotFoundError, subprocess.SubprocessError):
        results.append(('fail', 'Xcode', "Xcode(xcodebuild)를 찾을 수 없습니다. Xcode를 설치해주세요."))

    mode = get_wda_mode(config)

    # 2) 코드 서명 인증서 (자동 빌드에서만 필요)
    if mode == WDA_MODE_BUILD:
        try:
            out = _run(['security', 'find-identity', '-v', '-p', 'codesigning'])
            text = out.stdout or ''
            if re.search(r'Apple Development|iPhone Developer|Apple Distribution', text) and \
                    not re.search(r'\b0 valid identities found', text):
                results.append(('ok', '서명 인증서', 'Apple Development 인증서가 있습니다.'))
            else:
                results.append((
                    'fail', '서명 인증서',
                    "개발용 서명 인증서가 없습니다. Xcode > Settings > Accounts 에서 Apple ID로 로그인한 뒤 "
                    "'Manage Certificates…' 에서 Apple Development 인증서를 만들어주세요.",
                ))
        except (FileNotFoundError, subprocess.SubprocessError):
            results.append(('warn', '서명 인증서', "서명 인증서 확인에 실패했습니다. (security 명령 실행 불가)"))
    else:
        # 설치된 WDA 사용: 빌드가 없어 서명 인증서는 필요 없고, 대신 devicectl(iOS 17+)이 필요하다.
        try:
            out = _run(['xcrun', 'devicectl', '--version'])
            if out.returncode == 0:
                results.append(('ok', 'devicectl', (out.stdout.strip().splitlines() or ['사용 가능'])[0]))
            else:
                results.append(('warn', 'devicectl',
                                "xcrun devicectl 을 실행하지 못했습니다. Xcode 15 이상이 필요합니다."))
        except (FileNotFoundError, subprocess.SubprocessError):
            results.append(('warn', 'devicectl', "xcrun devicectl 을 실행하지 못했습니다. Xcode 15 이상이 필요합니다."))

    # 3) Appium xcuitest 드라이버
    version = _parse_version(xcuitest_version) if xcuitest_version else None
    if xcuitest_installed is True:
        label = f"설치되어 있습니다. (v{xcuitest_version})" if xcuitest_version else '설치되어 있습니다.'
        if mode == WDA_MODE_PREINSTALLED and version and version < PREINSTALLED_MIN_DRIVER:
            need = '.'.join(map(str, PREINSTALLED_MIN_DRIVER))
            results.append((
                'fail', 'Appium XCUITest 드라이버',
                f"v{xcuitest_version} 은 '설치된 WDA 사용'을 지원하지 않습니다. v{need} 이상이 필요합니다. "
                "터미널에서 'appium driver update xcuitest' 를 실행하세요. (Appium 2.0처럼 오래된 버전이면 Appium부터 "
                "업데이트해야 합니다) 또는 '자동 빌드' 방식을 사용하세요.",
            ))
        else:
            results.append(('ok', 'Appium XCUITest 드라이버', label))
    elif xcuitest_installed is False:
        results.append((
            'fail', 'Appium XCUITest 드라이버',
            "설치되어 있지 않습니다. 앱을 재시작하면 자동 설치를 시도하며, "
            "수동 설치는 'appium driver install xcuitest' 입니다.",
        ))
    else:
        results.append(('warn', 'Appium XCUITest 드라이버', "설치 여부를 확인하지 못했습니다. (Appium 준비 전일 수 있음)"))

    # 4) WDA 실행 설정
    if not is_wda_auto_configured(config):
        results.append((
            'warn', 'WDA 자동 실행 설정',
            "미설정 상태입니다. 'iOS 설정'에서 입력하면 Xcode 수동 실행 없이 자동으로 실행됩니다. "
            "(미설정 시에는 기존처럼 Xcode에서 Product > Test 를 먼저 실행해야 합니다)",
        ))
    else:
        invalid = validate_ios_config(config)
        if invalid:
            results.append(('fail', 'WDA 자동 실행 설정', ' / '.join(invalid)))
        elif mode == WDA_MODE_PREINSTALLED:
            results.append(('ok', 'WDA 자동 실행 설정',
                            f"설치된 WDA 사용, 번들 ID {normalize_wda_bundle_id(config['updatedWDABundleId'])}"))
        else:
            results.append(('ok', 'WDA 자동 실행 설정',
                            f"자동 빌드, Team ID {config['xcodeOrgId']}, 번들 ID {config['updatedWDABundleId']}"))

    return results


def format_prerequisite_lines(results):
    icon = {'ok': '✅', 'warn': '⚠️', 'fail': '❌'}
    lines = []
    for level, name, hint in results:
        lines.append(f"   {icon.get(level, '•')} {name}: {hint}")
    return lines


# --------------------------------------------------------------------------
# WDA 실행 실패 로그 → 사용자 안내
# --------------------------------------------------------------------------
_WDA_ERROR_HINTS = [
    (r"exited with code '?65'?|xcodebuild failed with code 65|code 65\b|Unable to launch WebDriverAgent because of xcodebuild failure",
     "WDA 빌드/서명에 실패했습니다(xcodebuild 코드 65). 'iOS 설정'의 Team ID·서명 ID·번들 ID를 확인하고, "
     "번들 ID는 다른 사람이 쓰지 않은 고유한 값(예: com.내이름.WebDriverAgentRunner)으로 바꿔보세요."),
    (r"No Account for Team|No profiles for|requires a development team|Signing for .* requires",
     "Xcode에 Apple ID 계정이 연결되어 있지 않거나 Team ID가 맞지 않습니다. "
     "Xcode > Settings > Accounts 에서 로그인 상태와 Team ID를 확인해주세요."),
    (r"Untrusted Developer|invalid code signature|profile has not been explicitly trusted|has not been explicitly trusted",
     "단말에서 개발자 앱을 신뢰해야 합니다. iPhone 설정 > 일반 > VPN 및 기기 관리 에서 개발자 앱을 '신뢰'로 설정해주세요."),
    (r"Developer Mode|developer mode",
     "iPhone의 개발자 모드가 꺼져 있습니다. 설정 > 개인정보 보호 및 보안 > 개발자 모드를 켜고 재부팅해주세요."),
    (r"Could not find a driver for automationName 'XCUITest'|driver.*xcuitest.*not.*installed|automationName.*XCUITest.*not",
     "Appium XCUITest 드라이버가 설치되어 있지 않습니다. 앱을 재시작하거나 'appium driver install xcuitest' 를 실행해주세요."),
    (r"xcodebuild.*(not found|No such file)|xcode-select: error|active developer directory",
     "Xcode 명령줄 도구를 찾지 못했습니다. Xcode 설치 후 'sudo xcode-select -s /Applications/Xcode.app' 를 실행해주세요."),
    (r"RemoteXPC|remotexpc",
     "이 단말/OS에서는 RemoteXPC 터널(appium-ios-remotexpc) 구성이 필요합니다. XCUITest 드라이버 문서를 참고하거나, "
     "'iOS 설정'에서 '자동 빌드' 방식으로 전환해주세요."),
    (r"devicectl",
     "devicectl 실행에 실패했습니다. iOS 17+ 단말과 Xcode 15+가 필요합니다. 단말 잠금 해제와 '신뢰' 상태를 확인하고, "
     "계속 실패하면 'iOS 설정'에서 '자동 빌드' 방식으로 전환해주세요."),
    (r"preinstalled|pre-installed|usePreinstalledWDA",
     "설치된 WDA를 실행하지 못했습니다. 'iOS 설정'의 번들 ID가 단말에 실제 설치된 WDA와 같은지('설치된 WDA 찾기'로 확인) "
     "보고, 맞는데도 실패하면 '자동 빌드' 방식으로 전환해주세요."),
    (r"WebDriverAgent.*(did not|didn't|not) (start|launch)|wdaLaunchTimeout|WDA.*timeout|Unable to start WebDriverAgent",
     "WDA 실행 시간이 초과되었습니다. 단말 잠금을 해제하고 USB 연결을 유지한 채 다시 시도해주세요. "
     "첫 실행은 빌드 때문에 수 분 걸릴 수 있습니다."),
]


def explain_wda_error(log_line):
    """로그 한 줄에서 WDA 관련 알려진 오류를 찾아 한국어 안내를 돌려준다. 없으면 None."""
    if not log_line:
        return None
    for pattern, hint in _WDA_ERROR_HINTS:
        if re.search(pattern, log_line, re.IGNORECASE):
            return hint
    return None
