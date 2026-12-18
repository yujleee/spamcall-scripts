"""프로그램 종료 시 iOS 단말의 WDA(WebDriverAgentRunner) 프로세스 종료

스크립트가 끝나도(`driver.quit()`) Appium은 WDA를 단말에 남겨 둔다. (다음 실행을 빠르게 하려는 의도적인 동작)
이 모듈은 '이 프로그램에서 iOS 스크립트를 실행한 단말'을 기억해 두었다가, 프로그램이 종료될 때
`xcrun devicectl`로 단말의 WDA 러너 프로세스를 찾아 종료한다. (Mac, iOS 17+/Xcode 15+)

- 종료 순서: Appium 서버(와 xcodebuild/iproxy 등 자식) 정리 → 단말의 WDA 프로세스 종료
- 실패해도 프로그램 종료를 막지 않는다. (예외를 밖으로 던지지 않고 상태 문자열로 돌려준다)
- 설정(`stopWdaOnExit`)으로 끌 수 있다.
"""
import atexit
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

from src.core.environment import _get_env_with_full_path
from src.device.ios_config import load_ios_config

# stop_wda_on_device() 반환 상태
STATUS_STOPPED = 'stopped'          # 종료함
STATUS_NOT_RUNNING = 'not_running'  # 이미 실행 중이 아니었음
STATUS_FAILED = 'failed'            # 종료하지 못함 (수동으로 닫아야 함)
STATUS_UNSUPPORTED = 'unsupported'  # Mac이 아니라 시도하지 않음
STATUS_NO_DEVICE = 'no_device'      # 단말 정보 없음

_DEVICECTL_TIMEOUT = 45
_lock = threading.Lock()
_used_udids = []


def mark_ios_session_used(udid):
    """이 프로그램에서 iOS 스크립트를 실행한 단말을 기억한다. (종료 시 정리 대상)"""
    if not udid:
        return
    with _lock:
        if udid not in _used_udids:
            _used_udids.append(udid)


def has_pending_wda_stop():
    """종료 시 WDA를 정리해야 하는지 (설정이 켜져 있고, iOS 단말을 사용한 적이 있는지)"""
    with _lock:
        used = bool(_used_udids)
    return used and bool(load_ios_config().get('stopWdaOnExit', True))


def _devicectl(args, timeout=_DEVICECTL_TIMEOUT):
    return subprocess.run(
        ['xcrun', 'devicectl'] + args,
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        timeout=timeout, env=_get_env_with_full_path(),
    )


def _mentions_wda(node):
    """이 노드(하위 포함)의 문자열 값 중 WebDriverAgent가 들어 있는 것이 있는지"""
    if isinstance(node, str):
        return 'webdriveragent' in node.lower()
    if isinstance(node, dict):
        return any(_mentions_wda(v) for v in node.values())
    if isinstance(node, list):
        return any(_mentions_wda(v) for v in node)
    return False


def _collect_wda_pids(node, pids):
    """devicectl 프로세스 목록 JSON에서 WDA 러너로 보이는 프로세스의 PID를 모은다.

    출력 구조가 바뀌어도 견디도록 특정 경로에 의존하지 않고, 'processIdentifier'(또는 'pid')를 가진 항목 중
    실행 파일 경로 등에 WebDriverAgent가 들어 있는 것만 고른다.
    """
    if isinstance(node, dict):
        pid = node.get('processIdentifier', node.get('pid'))
        if isinstance(pid, int) and not isinstance(pid, bool) and _mentions_wda(node) and pid not in pids:
            pids.append(pid)
        for value in node.values():
            _collect_wda_pids(value, pids)
    elif isinstance(node, list):
        for item in node:
            _collect_wda_pids(item, pids)


def parse_wda_pids(devicectl_json):
    try:
        data = json.loads(devicectl_json)
    except (TypeError, ValueError):
        return []
    pids = []
    _collect_wda_pids(data, pids)
    return pids


def find_wda_pids(udid):
    """단말에서 실행 중인 WDA 러너의 PID 목록. 조회 실패 시 RuntimeError."""
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, 'processes.json')
        result = _devicectl(['device', 'info', 'processes', '--device', udid, '--json-output', out_path])
        if not os.path.exists(out_path):
            detail = (result.stderr or result.stdout or '').strip().splitlines()
            raise RuntimeError("단말의 프로세스 목록을 가져오지 못했습니다."
                               + (f" ({detail[-1]})" if detail else ''))
        with open(out_path, 'r', encoding='utf-8', errors='replace') as f:
            return parse_wda_pids(f.read())


def _terminate_pid(udid, pid, extra_args=()):
    return _devicectl(['device', 'process', 'terminate', '--device', udid, '--pid', str(pid), *extra_args])


def stop_wda_on_device(udid, log=None):
    """단말(udid)의 WDA 러너 프로세스를 종료하고 상태 문자열을 돌려준다. 예외는 던지지 않는다."""
    say = log or (lambda *_: None)
    if not udid:
        return STATUS_NO_DEVICE
    if sys.platform != 'darwin':
        return STATUS_UNSUPPORTED

    try:
        pids = find_wda_pids(udid)
        if not pids:
            say(f"ℹ️ 단말({udid})에서 실행 중인 WDA가 없습니다.")
            return STATUS_NOT_RUNNING

        say(f"🍎 단말({udid})의 WDA 프로세스를 종료합니다. (PID {', '.join(map(str, pids))})")
        for pid in pids:
            _terminate_pid(udid, pid)
        time.sleep(1.0)

        remaining = [p for p in find_wda_pids(udid) if p in pids]
        if remaining:
            # 정상 종료 요청에 응답하지 않으면 강제 종료를 시도한다.
            for pid in remaining:
                _terminate_pid(udid, pid, ('--kill',))
            time.sleep(1.0)
            remaining = [p for p in find_wda_pids(udid) if p in pids]

        if remaining:
            say("⚠️ WDA를 종료하지 못했습니다. iPhone에서 'WebDriverAgentRunner' 앱을 직접 닫아주세요.")
            return STATUS_FAILED
        say("✅ WDA를 종료했습니다.")
        return STATUS_STOPPED
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        say(f"⚠️ WDA 종료 중 오류: {exc} — iPhone에서 'WebDriverAgentRunner' 앱을 직접 닫아주세요.")
        return STATUS_FAILED


def shutdown_ios_wda(log=None):
    """프로그램 종료 시 호출: Appium을 정리한 뒤, 사용했던 모든 iOS 단말의 WDA를 종료한다.

    여러 번 불려도(창 닫기 + atexit) 한 번만 동작한다. 반환: {udid: 상태}
    """
    with _lock:
        udids = list(_used_udids)
        _used_udids.clear()
    if not udids:
        return {}

    try:
        if not load_ios_config().get('stopWdaOnExit', True):
            return {}
    except Exception:
        pass  # 설정을 읽지 못하면 기본값(종료)으로 진행

    # Appium(및 xcodebuild/iproxy)을 먼저 정리해야 WDA 재시작이나 포트 포워딩이 남지 않는다.
    try:
        from src.device.adb import stop_appium_server
        stop_appium_server()
    except Exception:
        pass

    return {udid: stop_wda_on_device(udid, log) for udid in udids}


def _atexit_shutdown():
    # 창 닫기 외의 종료 경로(Ctrl+C, SIGTERM, 비정상 종료 직전 정리 등)를 위한 안전망
    try:
        shutdown_ios_wda()
    except Exception:
        pass


atexit.register(_atexit_shutdown)
