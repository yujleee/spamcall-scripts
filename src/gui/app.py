import os
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

from src.device.adb import (
    auto_open_appium_terminal,
    get_adb_status,
    get_xcuitest_version,
    is_xcuitest_installed,
    stop_appium_server,
)
from src.device.ios import check_ios_connection
from src.device.ios_config import (
    check_ios_prerequisites,
    describe_wda_mode,
    format_prerequisite_lines,
    is_wda_auto_configured,
    load_ios_config,
)
from src.runner.diagnostics import explain_error
from src.device.ios_wda import has_pending_wda_stop, mark_ios_session_used, shutdown_ios_wda
from src.gui.dialogs import show_ios_settings_dialog

# 프로그램 종료 시 단말의 WDA 종료를 기다리는 최대 시간(초)
WDA_STOP_GUI_TIMEOUT = 10
from src.runner.config import get_available_scripts
from src.runner.executor import execute_script, stop_running_script
from utils.font import get_log_font

os.environ['PYTHONIOENCODING'] = 'utf-8'


def create_gui():
    """GUI 생성 및 실행"""
    root = tk.Tk()
    root.title("Appium Script Runner")
    try:
        root.iconbitmap('./img/icon.ico')
    except Exception:
        pass
    root.geometry("900x780")

    device_info = {}
    current_thread = None
    platform_var = tk.StringVar(value="android")
    available_scripts = get_available_scripts(platform_var.get())
    tk_font = get_log_font()
    _log_queue = queue.Queue()

    def _process_log_queue():
        while True:
            try:
                message = _log_queue.get_nowait()
                log_text.config(state='normal')
                log_text.insert(tk.END, f"{message}\n")
                log_text.see(tk.END)
                log_text.config(state='disabled')
            except queue.Empty:
                break
        root.after(50, _process_log_queue)

    def log_message(message):
        _log_queue.put(message)

    def on_platform_change():
        """플랫폼 변경 시 연결 상태 초기화 및 스크립트 목록 갱신"""
        nonlocal device_info
        device_info = {}
        device_label.config(text="연결된 디바이스: 없음", foreground="red")
        info_text.config(state='normal', font=tk_font)
        info_text.delete(1.0, tk.END)
        info_text.config(state='disabled')
        run_button.config(state='disabled')
        _refresh_script_list()
        platform = platform_var.get()
        log_message(f"{'🤖 Android' if platform == 'android' else '🍎 iOS'} 모드로 전환됨")

    def on_check_connection(auto=False):
        """연결 확인 (백그라운드 스레드에서 실행해 GUI가 멈추지 않게 함)

        auto=True: 프로그램 시작 시 자동 점검. 실패해도 팝업은 띄우지 않고 안내만 표시.
        """
        platform = platform_var.get()
        connect_button.config(state='disabled')
        log_message("🔍 iOS 디바이스 연결 확인 중..." if platform == "ios" else "🔍 ADB 연결 확인 중...")

        def worker():
            if platform == "ios":
                result = check_ios_connection()
                status = {
                    'status': 'ok' if result else 'no_device',
                    'info': result,
                    'preflight': check_ios_prerequisites(load_ios_config(), is_xcuitest_installed(), get_xcuitest_version()),
                    'guide': (
                        "연결된 iOS 디바이스가 없습니다.\n\n확인사항:\n"
                        "1. 케이블 연결 후 iPhone에서 '신뢰' 선택\n"
                        "2. iPhone에서 개발자 모드 활성화 (iOS 16+)\n"
                        "3. libimobiledevice 설치 여부 확인 (brew install libimobiledevice)"
                    ),
                }
            else:
                status = get_adb_status()
            try:
                root.after(0, lambda: _apply_connection_result(platform, status, auto))
            except (RuntimeError, tk.TclError):
                pass  # 확인하는 사이 창이 닫힌 경우

        threading.Thread(target=worker, daemon=True).start()

    def _apply_connection_result(platform, status, auto):
        nonlocal device_info
        connect_button.config(state='normal')

        # 확인하는 사이 플랫폼을 바꿨다면 이 결과는 버린다
        if platform != platform_var.get():
            return

        if status.get('preflight'):
            log_message("📋 iOS 사전 점검")
            for line in format_prerequisite_lines(status['preflight']):
                log_message(line)

        result = status.get('info') if status.get('status') == 'ok' else None

        if not result:
            device_label.config(text="연결된 디바이스: ❌ 없음", foreground="red")
            info_text.config(state='normal', font=tk_font)
            info_text.delete(1.0, tk.END)
            info_text.insert(1.0, status.get('guide', '디바이스를 확인할 수 없습니다.'))
            info_text.config(state='disabled')
            run_button.config(state='disabled')
            reason = status.get('guide', '연결된 디바이스를 찾을 수 없습니다.').splitlines()[0]
            log_message(f"❌ {reason}")
            device_info = {}

            # USB 디버깅 미허용 / ADB 없음은 사용자가 바로 조치해야 하므로 수동 확인 시 팝업으로도 안내
            if not auto and status.get('status') == 'unauthorized':
                messagebox.showwarning(
                    "⚠️ USB 디버깅 허용 필요",
                    "단말 화면에 'USB 디버깅을 허용하시겠습니까?' 팝업이 떠 있는지 확인하고\n"
                    "'허용'을 선택한 뒤 다시 '디바이스 연결'을 눌러주세요.",
                )
            elif not auto and status.get('status') == 'adb_missing':
                messagebox.showwarning(
                    "⚠️ ADB를 찾을 수 없음",
                    "ADB가 설치되어 있지 않거나 PATH에 없습니다.\n"
                    "포터블 버전은 최초 실행 시 자동 설치가 끝났는지 확인해주세요.",
                )
            return

        device_info = result
        platform_tag = "🍎 iOS" if platform == "ios" else "🤖 Android"
        device_label.config(
            text=f"✅ 연결된 디바이스: {device_info['deviceName']}",
            foreground="green",
            font=tk_font,
        )
        info_text.config(state='normal', font=tk_font)
        info_text.delete(1.0, tk.END)
        info_text.insert(
            1.0,
            f"📱 모델: {device_info['model']}\n"
            f"⚙️  OS: {platform_tag} {device_info['platformVersion']}\n"
            f"🔗 디바이스 ID: {device_info['deviceName']}",
        )
        info_text.config(state='disabled')

        if available_scripts:
            run_button.config(state='normal')

        log_message(f"✅ 디바이스 연결 완료: {device_info['deviceName']}")
        log_message(f"   📱 {device_info['model']} ({platform_tag} {device_info['platformVersion']})")
        if status.get('count', 1) > 1:
            log_message(f"   ⚠️ 디바이스가 {status['count']}대 연결되어 있어 첫 번째 단말을 사용합니다.")

    def on_run_script():
        nonlocal current_thread

        try:
            number_prefix = number_prefix_var.get()
            start_num = int(start_num_var.get())
            end_num = int(end_num_var.get())
            word_count = int(word_count_var.get())

            if len(number_prefix) != 3 or not number_prefix.isdigit():
                messagebox.showwarning("⚠️ 경고", "국번은 숫자 3자리로 입력해주세요.")
                return

            if start_num > end_num:
                messagebox.showwarning("⚠️ 경고", "시작 번호가 마지막 번호보다 큽니다.")
                return
            if start_num <= 0 or end_num <= 0:
                messagebox.showwarning("⚠️ 경고", "1 이상의 숫자를 입력해주세요.")
                return
            if word_count <= 0:
                messagebox.showwarning("⚠️ 경고", "추가할 단어 갯수는 1 이상의 숫자를 입력해주세요.")
                return
            if word_count > 300:
                messagebox.showwarning("⚠️ 경고", "추가할 단어 갯수는 최대 300개까지 가능합니다.")
                return
        except ValueError:
            messagebox.showwarning("⚠️ 경고", "올바른 숫자를 입력해주세요.")
            return

        selected_display_name = script_var.get()
        if not selected_display_name:
            messagebox.showwarning("⚠️ 경고", "실행할 스크립트를 선택해주세요.")
            return

        if not device_info:
            messagebox.showwarning("⚠️ 경고", "먼저 디바이스 연결을 확인해주세요.")
            return

        script_filename = available_scripts.get(selected_display_name)
        if not script_filename:
            messagebox.showerror("⛔️ 오류", "선택된 스크립트 파일을 찾을 수 없습니다.")
            return

        script_path = os.path.join("scripts", script_filename)
        if not os.path.exists(script_path):
            messagebox.showerror("⛔️ 오류", f"스크립트 파일이 존재하지 않습니다: {script_path}")
            return

        log_text.config(state='normal')
        log_text.delete(1.0, tk.END)
        log_text.config(state='disabled')

        run_button.config(state='disabled')
        stop_button.config(state='normal')
        script_combo.config(state='disabled')

        platform = platform_var.get()
        if platform == "ios":
            mark_ios_session_used(device_info['deviceName'])  # 프로그램 종료 시 이 단말의 WDA를 정리
        platform_tag = "🍎 iOS" if platform == "ios" else "🤖 Android"
        log_message("=" * 60)
        log_message(f"🚀 스크립트 실행 시작: {selected_display_name}")
        log_message(f"📁 파일: {script_filename}")
        log_message(f"📱 디바이스: {device_info['deviceName']}")
        log_message(f"{platform_tag} OS 버전: {device_info['platformVersion']}")
        log_message("=" * 60)

        def on_finish():
            def _on_finish_ui():
                run_button.config(state='normal')
                stop_button.config(state='disabled')
                script_combo.config(state='readonly')
                log_message("=" * 60)
            root.after(0, _on_finish_ui)

        shown_hints = set()

        def run_log(message):
            log_message(message)
            if str(message).startswith("💡"):
                return  # 이미 안내 문구인 줄은 다시 분석하지 않는다
            hint = explain_error(message, platform)
            if hint and hint not in shown_hints:
                shown_hints.add(hint)
                log_message(f"💡 {hint}")

        current_thread = execute_script(
            script_filename,
            device_info['deviceName'],
            device_info['platformVersion'],
            platform_name=platform,
            number_prefix=number_prefix,
            start_num=start_num,
            end_num=end_num,
            word_count=word_count,
            log_callback=run_log,
            finish_callback=on_finish,
        )

    def on_stop_script():
        log_message("⏹️ 스크립트 중지 요청...")
        stop_running_script()
        messagebox.showinfo("⚠️ 알림", "스크립트가 중지 되었습니다.")
        run_button.config(state='normal')
        stop_button.config(state='disabled')
        script_combo.config(state='readonly')

    def _refresh_script_list():
        nonlocal available_scripts
        available_scripts = get_available_scripts(platform_var.get())
        script_combo['values'] = list(available_scripts.keys())
        script_var.set('')

    def refresh_scripts():
        _refresh_script_list()
        if available_scripts:
            log_message(f"📝 발견된 스크립트: {len(available_scripts)}개")
            for display_name, filename in available_scripts.items():
                log_message(f"   • {display_name} ({filename})")
        else:
            log_message("⚠️ scripts 폴더에서 등록된 스크립트를 찾을 수 없습니다.")
            log_message("   SCRIPT_MAPPING에 스크립트를 추가해주세요.")

    # ===== UI 구성 =====
    main_frame = ttk.Frame(root, padding="10")
    main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

    # 1. 디바이스 연결 섹션
    adb_frame = ttk.LabelFrame(main_frame, text="📱 디바이스 연결", padding="10")
    adb_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

    # 플랫폼 선택 행
    platform_frame = ttk.Frame(adb_frame)
    platform_frame.grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))

    ttk.Label(platform_frame, text="플랫폼:").grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
    ttk.Radiobutton(
        platform_frame, text="🤖 Android", variable=platform_var,
        value="android", command=on_platform_change,
    ).grid(row=0, column=1, padx=(0, 6))
    ttk.Radiobutton(
        platform_frame, text="🍎 iOS", variable=platform_var,
        value="ios", command=on_platform_change,
    ).grid(row=0, column=2)

    ios_status_label = ttk.Label(platform_frame, text="")

    def _refresh_ios_status():
        mode_text = describe_wda_mode(load_ios_config())
        if mode_text:
            ios_status_label.config(text=f"WDA 실행: {mode_text}", foreground="green")
        else:
            ios_status_label.config(text="WDA 자동 실행: 미설정 (Xcode 수동 실행 필요)", foreground="#888888")

    def on_ios_settings_saved(cfg):
        _refresh_ios_status()
        if cfg is None:
            log_message("ℹ️ iOS 설정을 지웠습니다. 기존(수동) 방식으로 동작합니다.")
        elif is_wda_auto_configured(cfg):
            log_message("✅ iOS 설정을 저장했습니다. 다음 실행부터 WDA를 자동으로 준비합니다.")
        else:
            log_message("✅ iOS 설정을 저장했습니다. WDA 자동 실행은 미설정이라 기존(수동) 방식으로 동작합니다.")

    def on_open_ios_settings():
        show_ios_settings_dialog(
            root,
            udid_provider=lambda: device_info.get('deviceName') if platform_var.get() == 'ios' else None,
            on_saved=on_ios_settings_saved,
        )

    ttk.Button(platform_frame, text="⚙️ iOS 설정", command=on_open_ios_settings).grid(
        row=0, column=3, padx=(16, 8)
    )
    ios_status_label.grid(row=0, column=4, sticky=tk.W)
    _refresh_ios_status()

    # 연결 버튼 / 상태 행
    connection_frame = ttk.Frame(adb_frame)
    connection_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E))

    connect_button = ttk.Button(connection_frame, text="디바이스 연결", command=on_check_connection)
    connect_button.grid(row=0, column=0, padx=(0, 10))

    device_label = ttk.Label(connection_frame, text="연결된 디바이스: 없음", foreground="red")
    device_label.grid(row=0, column=1, sticky=tk.W)

    info_text = tk.Text(adb_frame, height=7, width=70, state='disabled', font=tk_font, bg='#f8f8f8', fg='#000000')
    info_text.grid(row=2, column=0, columnspan=2, pady=(10, 0), sticky=(tk.W, tk.E))

    # 2. 스크립트 선택 섹션
    script_frame = ttk.LabelFrame(main_frame, text="📜 스크립트 선택", padding="10")
    script_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

    selection_frame = ttk.Frame(script_frame)
    selection_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E))

    ttk.Label(selection_frame, text="실행할 스크립트").grid(row=0, column=0, sticky=tk.W)

    script_var = tk.StringVar()
    script_combo = ttk.Combobox(
        selection_frame,
        textvariable=script_var,
        values=list(available_scripts.keys()),
        state="readonly",
        width=50,
    )
    script_combo.grid(row=0, column=1, padx=(10, 0), sticky=(tk.W, tk.E))

    ttk.Button(selection_frame, text="새로고침", command=refresh_scripts).grid(
        row=0, column=2, padx=(5, 0)
    )

    # 3. 번호/단어 범위 설정
    range_frame = ttk.LabelFrame(
        main_frame, text="🔢 번호 및 단어 추가 범위 설정 (1부터 가능)", padding="10"
    )
    range_frame.grid(row=2, column=0, columnspan=5, sticky=(tk.W, tk.E), pady=(0, 10))

    ttk.Label(range_frame, text="국번 세 자리:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
    number_prefix_var = tk.StringVar(value="070")
    prefix_vcmd = (
        root.register(lambda value: (value.isascii() and value.isdigit() and len(value) <= 3) or value == ""),
        "%P",
    )
    ttk.Entry(
        range_frame,
        textvariable=number_prefix_var,
        width=5,
        validate="key",
        validatecommand=prefix_vcmd,
    ).grid(row=0, column=1, padx=(0, 10))

    ttk.Label(range_frame, text="시작 번호:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
    start_num_var = tk.StringVar(value="1")
    ttk.Entry(range_frame, textvariable=start_num_var, width=8).grid(row=0, column=3, padx=(0, 10))

    ttk.Label(range_frame, text="마지막 번호:").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
    end_num_var = tk.StringVar(value="600")
    ttk.Entry(range_frame, textvariable=end_num_var, width=8).grid(row=0, column=5, padx=(0, 10))

    ttk.Label(range_frame, text="추가할 단어 갯수:").grid(row=0, column=6, sticky=tk.W, padx=(0, 5))
    word_count_var = tk.StringVar(value="200")
    ttk.Entry(range_frame, textvariable=word_count_var, width=8).grid(row=0, column=7)

    # 4. 실행 버튼들
    button_frame = ttk.Frame(main_frame)
    button_frame.grid(row=3, column=0, columnspan=2, pady=(0, 2))

    run_button = ttk.Button(button_frame, text="🚀 스크립트 실행", command=on_run_script, state='disabled')
    run_button.grid(row=0, column=0, padx=(0, 10))

    stop_button = ttk.Button(button_frame, text="⏹️ 실행 중지", command=on_stop_script, state='disabled')
    stop_button.grid(row=0, column=1)

    # 5. 로그 출력 섹션
    log_frame = ttk.LabelFrame(main_frame, text="📋 진행 로그", padding="20")
    log_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))

    log_text = scrolledtext.ScrolledText(
        log_frame,
        height=20,
        state='disabled',
        font=tk_font,
        bg="#2c2c2c",
        fg="#F1F1F1",
        insertbackground='#ffffff',
    )
    log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

    def _copy_log_selection(event=None):
        try:
            log_text.event_generate("<<Copy>>")
        except tk.TclError:
            pass
        return "break"

    def _select_all_log(event=None):
        log_text.tag_add(tk.SEL, "1.0", tk.END)
        log_text.mark_set(tk.INSERT, "1.0")
        return "break"

    log_context_menu = tk.Menu(log_text, tearoff=0)
    log_context_menu.add_command(label="복사", command=_copy_log_selection)
    log_context_menu.add_command(label="전체 선택", command=_select_all_log)

    def _show_log_context_menu(event):
        log_context_menu.tk_popup(event.x_root, event.y_root)

    log_text.bind("<Command-c>", _copy_log_selection)
    log_text.bind("<Control-c>", _copy_log_selection)
    log_text.bind("<Button-2>", _show_log_context_menu)
    log_text.bind("<Button-3>", _show_log_context_menu)
    log_text.bind("<Control-Button-1>", _show_log_context_menu)

    main_frame.columnconfigure(1, weight=1)
    main_frame.rowconfigure(4, weight=1)
    log_frame.columnconfigure(0, weight=1)
    log_frame.rowconfigure(0, weight=1)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    selection_frame.columnconfigure(1, weight=1)
    connection_frame.columnconfigure(1, weight=1)

    log_message("🚀 Appium Script Runner v1.0")
    log_message("   • 스팸 전화번호 및 차단 단어 자동 추가 프로그램 (Android / iOS)")
    log_message("   • 최대 등록 한도 팝업 확인용 (스크립트별 일정 시간 소요)")
    log_message("   • 실행 전 APPIUM 환경 설정이 필요합니다.")
    log_message("=" * 60)
    log_message("📋 사용방법:")
    log_message("   1. 플랫폼 선택 (Android / iOS)")
    log_message("   2. 디바이스 연결 확인")
    log_message("   3. 스크립트 선택")
    log_message("      ❗ 스크립트 실행 전, 연결한 단말에서 해당 기능 화면으로 진입해주세요.")
    log_message("      예) 익시오 스팸번호 추가 - 설정 > 스팸 알림 및 수신 차단 > 전화 차단 진입")
    log_message("   4. 스크립트 실행")
    log_message("=" * 60)

    refresh_scripts()

    closing = {'started': False}

    def on_close():
        if closing['started']:
            return  # WDA 종료를 기다리는 중에 닫기를 다시 눌러도 무시
        stop_running_script()
        stop_appium_server()

        if not has_pending_wda_stop():
            root.destroy()
            return

        # iOS 단말의 WDA 종료는 수 초~수십 초 걸릴 수 있어, 창이 멈춘 것처럼 보이지 않도록 로그를 보여주며 기다린다.
        closing['started'] = True
        run_button.config(state='disabled')
        log_message("=" * 60)
        log_message(f"🍎 iOS WDA를 종료하는 중입니다. (최대 {WDA_STOP_GUI_TIMEOUT}초) 잠시만 기다려주세요...")
        worker = threading.Thread(target=lambda: shutdown_ios_wda(log=log_message), daemon=True)
        worker.start()
        deadline = time.monotonic() + WDA_STOP_GUI_TIMEOUT

        def wait_then_destroy():
            if worker.is_alive() and time.monotonic() < deadline:
                root.after(200, wait_then_destroy)
                return
            root.destroy()

        wait_then_destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.after(50, _process_log_queue)
    root.after(1000, auto_open_appium_terminal, log_message)
    root.after(1500, lambda: on_check_connection(auto=True))

    root.mainloop()
