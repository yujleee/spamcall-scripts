import queue
import sys
import threading
import tkinter as tk
from tkinter import scrolledtext
from utils.font import get_log_font
from utils.theme import muted_color, palette, text_colors

tk_font = get_log_font()


def show_environment_check_result(check_result, parent=None):
    """환경 체크 결과를 GUI 팝업으로 표시"""
    if parent is None:
        root = tk.Tk()
        root.withdraw()
        parent = root
        should_destroy_parent = True
    else:
        should_destroy_parent = False

    result_window = tk.Toplevel(parent)
    result_window.title("시스템 환경 체크 결과")
    result_window.geometry("500x400")
    result_window.resizable(False, False)
    result_window.transient(parent)
    result_window.grab_set()

    frame = tk.Frame(result_window, padx=20, pady=20)
    frame.pack(fill=tk.BOTH, expand=True)

    tk.Label(frame, text="🔍 시스템 환경 체크 결과", font=(tk_font[0], 12, 'bold')).pack(pady=(0, 15))

    result_text = scrolledtext.ScrolledText(frame, width=50, height=15, font=tk_font, **text_colors(result_window))
    result_text.pack(pady=(0, 15))

    result_text.tag_configure('success', foreground=palette(result_window)['success'])
    result_text.tag_configure('error', foreground=palette(result_window)['error'])

    def add_line(text, tag=''):
        result_text.insert(tk.END, text + '\n', tag)

    add_line("🔍 시스템 실행환경 확인 결과:")

    for tool, label in [('node', 'Node.js'), ('appium', 'Appium'), ('adb', 'ADB')]:
        info = check_result.get(tool, {})
        if info.get('available'):
            add_line(f"✅ {label}: {info.get('version', 'Unknown')}", 'success')
        else:
            add_line(f"❌ {label}: 설치되지 않음", 'error')

    result_text.configure(state='disabled')

    tk.Button(frame, text="확인", font=tk_font, command=result_window.destroy, width=20).pack(pady=(10, 0))

    result_window.wait_window(result_window)

    if should_destroy_parent and hasattr(parent, 'destroy'):
        parent.destroy()


def show_missing_tools_dialog(missing_tools):
    """누락된 도구를 표시하고 프로그램 종료"""
    tool_descriptions = {
        'node': 'JavaScript 런타임 환경',
        'appium': '모바일 앱 자동화 프레임워크. node.js 선행 설치 필요.',
        'adb': 'Android Debug Bridge',
    }

    root = tk.Tk()
    root.title("실행환경 설정")
    root.geometry("450x400")
    root.resizable(False, False)
    root.eval('tk::PlaceWindow . center')

    main_frame = tk.Frame(root, padx=30, pady=30)
    main_frame.pack(fill=tk.BOTH, expand=True)

    tk.Label(
        main_frame,
        text="⚠️ 일부 도구가 누락됨",
        font=(tk_font[0], 14, 'bold'),
        fg='#FF9800',
    ).pack(pady=(0, 15))

    details_frame = tk.LabelFrame(main_frame, text="누락된 도구 목록", font=tk_font, padx=10, pady=10)
    details_frame.pack(pady=(0, 15), fill=tk.BOTH, expand=True)

    details_text = scrolledtext.ScrolledText(
        details_frame, width=45, height=2, font=tk_font, bg='#fff5f5', fg='#333333', wrap=tk.WORD
    )
    details_text.pack(fill=tk.BOTH, expand=True)
    details_text.tag_configure('tool_name', foreground='red', font=(tk_font[0], tk_font[1], 'bold'))
    details_text.tag_configure('status', foreground='#666666')
    details_text.tag_configure('desc', foreground='#888888')

    for tool in missing_tools:
        details_text.insert(tk.END, f"❌ {tool.upper()}\n", 'tool_name')
        details_text.insert(tk.END, "   상태: 설치되지 않음\n", 'status')
        if tool in tool_descriptions:
            details_text.insert(tk.END, f"   설명: {tool_descriptions[tool]}\n", 'desc')
        details_text.insert(tk.END, "\n")

    details_text.configure(state='disabled')

    tk.Label(
        main_frame,
        text="위 도구들을 시스템에 설치한 후\n다시 실행해주세요.",
        font=tk_font,
        fg='#555555',
        justify=tk.CENTER,
    ).pack(pady=(10, 20))

    btn_frame = tk.Frame(main_frame, bg='#f44336', cursor='hand2')
    btn_frame.pack(pady=(5, 0))

    btn_label = tk.Label(
        btn_frame,
        text="🚪 프로그램 종료",
        font=(tk_font[0], tk_font[1], 'bold'),
        bg='#f44336',
        fg='white',
        padx=40,
        pady=12,
        cursor='hand2',
    )
    btn_label.pack()

    def on_btn_click(e=None):
        root.quit()

    def on_btn_enter(e):
        btn_frame.config(bg='#d32f2f')
        btn_label.config(bg='#d32f2f')

    def on_btn_leave(e):
        btn_frame.config(bg='#f44336')
        btn_label.config(bg='#f44336')

    for widget in (btn_frame, btn_label):
        widget.bind('<Button-1>', on_btn_click)
        widget.bind('<Enter>', on_btn_enter)
        widget.bind('<Leave>', on_btn_leave)

    root.mainloop()
    root.destroy()
    sys.exit(0)


def show_runtime_install_dialog():
    """포터블 런타임 다운로드/설치 진행 다이얼로그. 설치 성공 여부 반환."""
    result = [False]
    log_queue = queue.Queue()

    dialog = tk.Tk()
    dialog.title("포터블 환경 설치")
    dialog.geometry("520x430")
    dialog.resizable(False, False)
    dialog.eval('tk::PlaceWindow . center')

    main_frame = tk.Frame(dialog, padx=20, pady=20)
    main_frame.pack(fill=tk.BOTH, expand=True)

    tk.Label(
        main_frame,
        text="📦 포터블 실행환경 설치",
        font=(tk_font[0], 14, 'bold'),
    ).pack(pady=(0, 8))

    tk.Label(
        main_frame,
        text="Node.js · Appium · ADB를 자동으로 다운로드합니다.\n인터넷 연결이 필요하며 수 분이 소요될 수 있습니다.",
        font=tk_font,
        fg='#555555',
        justify=tk.CENTER,
    ).pack(pady=(0, 12))

    log_text = scrolledtext.ScrolledText(
        main_frame, height=12, font=tk_font,
        bg='#2c2c2c', fg='#f1f1f1', state='disabled',
    )
    log_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

    status_label = tk.Label(main_frame, text="설치 준비 중...", font=tk_font, fg='#FF9800')
    status_label.pack()

    close_btn_frame = tk.Frame(main_frame, bg='#888888', cursor='hand2')
    close_btn_frame.pack(pady=(8, 0))
    close_btn_label = tk.Label(
        close_btn_frame, text="닫기", font=(tk_font[0], tk_font[1], 'bold'),
        bg='#888888', fg='white', padx=40, pady=10, cursor='hand2',
    )
    close_btn_label.pack()

    def _close(e=None):
        dialog.destroy()

    for w in (close_btn_frame, close_btn_label):
        w.bind('<Button-1>', _close)

    def _process_queue():
        while True:
            try:
                msg = log_queue.get_nowait()
                log_text.config(state='normal')
                log_text.insert(tk.END, msg + '\n')
                log_text.see(tk.END)
                log_text.config(state='disabled')
            except queue.Empty:
                break
        if dialog.winfo_exists():
            dialog.after(100, _process_queue)

    def _run_install():
        import utils.safe_print as sp
        original_safe_print = sp.safe_print
        sp.safe_print = log_queue.put
        try:
            from src.core.runtime import install_runtime
            result[0] = install_runtime()
        finally:
            sp.safe_print = original_safe_print

        if not dialog.winfo_exists():
            return
        if result[0]:
            dialog.after(0, lambda: status_label.config(text="✅ 설치 완료!", fg='green'))
            dialog.after(0, lambda: close_btn_frame.config(bg='#4CAF50'))
            dialog.after(0, lambda: close_btn_label.config(bg='#4CAF50', text="완료 — 닫기"))
        else:
            dialog.after(0, lambda: status_label.config(
                text="❌ 설치 실패. 인터넷 연결을 확인하세요.", fg='red'))
            dialog.after(0, lambda: close_btn_frame.config(bg='#f44336'))
            dialog.after(0, lambda: close_btn_label.config(bg='#f44336', text="닫기"))

    dialog.after(100, _process_queue)
    threading.Thread(target=_run_install, daemon=True).start()

    dialog.mainloop()
    return result[0]


def show_ios_settings_dialog(parent, on_saved=None, udid_provider=None):
    """iOS WDA 자동 실행 설정 팝업

    - 자동 빌드: Team ID / 서명 ID / WDA 번들 ID 로 xcodebuild 가 WDA를 빌드·설치·실행
    - 설치된 WDA 사용: 단말에 이미 설치된 WDA를 빌드 없이 실행 (번들 ID만 필요)
    udid_provider: 연결된 iOS 단말의 UDID를 돌려주는 함수 ('설치된 WDA 찾기'에 사용)
    """
    from tkinter import messagebox, ttk
    from src.device.adb import get_xcuitest_version, is_xcuitest_installed
    from src.device.ios_config import (
        SIGNING_ID_CHOICES,
        WDA_MODE_BUILD,
        WDA_MODE_PREINSTALLED,
        check_ios_prerequisites,
        detect_team_id_candidates,
        find_installed_wda_bundle_ids,
        format_prerequisite_lines,
        get_wda_mode,
        load_ios_config,
        normalize_wda_bundle_id,
        save_ios_config,
        validate_ios_config,
    )

    config = load_ios_config()

    win = tk.Toplevel(parent)
    win.title("iOS 설정 (WDA 자동 실행)")
    win.geometry("700x760")
    win.transient(parent)
    win.grab_set()

    frame = ttk.Frame(win, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(frame, text="🍎 WDA 자동 실행 설정", font=(tk_font[0], 12, 'bold')).pack(anchor=tk.W)
    ttk.Label(
        frame,
        justify=tk.LEFT,
        wraplength=660,
        text=(
            "한 번 설정해 두면 Xcode에서 'Product > Test'를 직접 실행하지 않아도 스크립트 실행 시 WDA가 자동으로 준비됩니다.\n"
            "아무것도 입력하지 않으면 기존 방식(Xcode에서 WDA를 미리 실행)으로 동작합니다.\n"
            "※ Xcode 설치, Apple ID 로그인, iPhone 개발자 모드/개발자 앱 신뢰는 미리 되어 있어야 합니다."
        ),
    ).pack(anchor=tk.W, pady=(6, 10))

    muted = muted_color(win)

    mode_var = tk.StringVar(value=get_wda_mode(config))
    mode_frame = ttk.LabelFrame(frame, text="WDA 실행 방식", padding=(10, 6))
    mode_frame.pack(fill=tk.X)
    ttk.Radiobutton(
        mode_frame, variable=mode_var, value=WDA_MODE_BUILD,
        text="🔨 자동 빌드 — xcodebuild로 WDA를 빌드·설치·실행 (Team ID/서명 ID 필요)",
    ).pack(anchor=tk.W)
    ttk.Radiobutton(
        mode_frame, variable=mode_var, value=WDA_MODE_PREINSTALLED,
        text="📲 설치된 WDA 사용 — 단말에 이미 설치된 WDA를 빌드 없이 실행 (번들 ID만 필요)",
    ).pack(anchor=tk.W, pady=(4, 0))
    ttk.Label(
        mode_frame, foreground=muted, justify=tk.LEFT, wraplength=640,
        text="'설치된 WDA 사용'은 iOS 17+ 단말, XCUITest 드라이버 7.4.0 이상이 필요합니다. "
             "(iOS 27+에서는 RemoteXPC 터널이 필요할 수 있습니다) 맞지 않으면 '자동 빌드'를 사용하세요.",
    ).pack(anchor=tk.W, pady=(4, 0))

    form = ttk.Frame(frame)
    form.pack(fill=tk.X, pady=(10, 0))
    form.columnconfigure(1, weight=1)

    team_var = tk.StringVar(value=config.get('xcodeOrgId', ''))
    signing_var = tk.StringVar(value=config.get('xcodeSigningId', 'Apple Development'))
    bundle_var = tk.StringVar(value=config.get('updatedWDABundleId', ''))
    register_var = tk.BooleanVar(value=bool(config.get('allowProvisioningDeviceRegistration', True)))
    stop_var = tk.BooleanVar(value=bool(config.get('stopWdaOnExit', True)))

    ttk.Label(form, text="Team ID").grid(row=0, column=0, sticky=tk.W, pady=4)
    team_combo = ttk.Combobox(form, textvariable=team_var, values=[], width=30)
    team_combo.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(10, 6), pady=4)
    find_team_button = ttk.Button(form, text="후보 찾기")
    find_team_button.grid(row=0, column=2, pady=4)
    ttk.Label(
        form, foreground=muted, text="영문 대문자/숫자 10자리 (Apple Developer > Membership 또는 '후보 찾기')",
    ).grid(row=1, column=1, columnspan=2, sticky=tk.W, padx=(10, 0))

    ttk.Label(form, text="서명 ID").grid(row=2, column=0, sticky=tk.W, pady=(10, 4))
    signing_combo = ttk.Combobox(form, textvariable=signing_var, values=list(SIGNING_ID_CHOICES), width=30)
    signing_combo.grid(row=2, column=1, sticky=(tk.W, tk.E), padx=(10, 6), pady=(10, 4))

    ttk.Label(form, text="WDA 번들 ID").grid(row=3, column=0, sticky=tk.W, pady=(10, 4))
    bundle_combo = ttk.Combobox(form, textvariable=bundle_var, values=[], width=30)
    bundle_combo.grid(row=3, column=1, sticky=(tk.W, tk.E), padx=(10, 6), pady=(10, 4))
    find_wda_button = ttk.Button(form, text="설치된 WDA 찾기")
    find_wda_button.grid(row=3, column=2, pady=(10, 4))
    bundle_hint = ttk.Label(form, foreground=muted, justify=tk.LEFT, wraplength=520)
    bundle_hint.grid(row=4, column=1, columnspan=2, sticky=tk.W, padx=(10, 0))

    register_check = ttk.Checkbutton(
        frame, variable=register_var,
        text="프로비저닝에 단말이 없으면 자동 등록 (Xcode에 Apple ID 로그인 필요)",
    )
    register_check.pack(anchor=tk.W, pady=(12, 0))
    ttk.Checkbutton(
        frame, variable=stop_var,
        text="프로그램을 종료할 때 WDA도 함께 종료 (이 프로그램에서 iOS 스크립트를 실행한 경우)",
    ).pack(anchor=tk.W, pady=(4, 8))

    result_box = scrolledtext.ScrolledText(frame, height=9, font=tk_font, state='disabled', **text_colors(win))
    result_box.pack(fill=tk.BOTH, expand=True, pady=(4, 8))

    def show_result(lines):
        result_box.config(state='normal')
        result_box.delete(1.0, tk.END)
        result_box.insert(tk.END, "\n".join(lines))
        result_box.config(state='disabled')

    def apply_mode(*_):
        """방식에 따라 필요 없는 입력칸을 비활성화하고 안내 문구를 바꾼다."""
        build = mode_var.get() == WDA_MODE_BUILD
        for widget in (team_combo, signing_combo, find_team_button, register_check):
            widget.config(state='normal' if build else 'disabled')
        bundle_hint.config(
            text=("다른 사람과 겹치지 않는 값. 예) com.내이름.WebDriverAgentRunner\n"
                  "※ 이전에 Xcode로 실행했던 WDA와 같은 번들 ID를 쓰면 새 프로비저닝 없이 서명 오류를 줄일 수 있습니다."
                  if build else
                  "단말에 설치된 WDA의 번들 ID. '설치된 WDA 찾기'로 확인하세요. (끝의 .xctrunner는 자동 처리됩니다)")
        )
    mode_var.trace_add('write', apply_mode)
    apply_mode()

    def current_config():
        return {
            'wdaLaunchMode': mode_var.get(),
            'xcodeOrgId': team_var.get().strip().upper(),
            'xcodeSigningId': signing_var.get().strip(),
            'updatedWDABundleId': normalize_wda_bundle_id(bundle_var.get()),
            'allowProvisioningDeviceRegistration': bool(register_var.get()),
            'stopWdaOnExit': bool(stop_var.get()),
        }

    def run_in_background(work, done):
        """무거운 작업은 별도 스레드에서 실행하고 결과만 UI 스레드에서 반영한다."""
        def target():
            try:
                value, error = work(), None
            except Exception as exc:  # 작업 실패는 화면에 안내로 보여준다
                value, error = None, exc
            try:
                win.after(0, lambda: done(value, error))
            except (RuntimeError, tk.TclError):
                pass  # 그 사이 창이 닫힌 경우
        threading.Thread(target=target, daemon=True).start()

    def on_find_team_ids():
        find_team_button.config(state='disabled')
        show_result(["🔍 키체인에서 Team ID 후보를 찾는 중..."])

        def done(candidates, error):
            find_team_button.config(state='normal' if mode_var.get() == WDA_MODE_BUILD else 'disabled')
            if error:
                show_result([f"⚠️ 후보를 찾지 못했습니다: {error}"])
            elif candidates:
                team_combo['values'] = candidates
                if not team_var.get().strip():
                    team_var.set(candidates[0])
                show_result([f"✅ Team ID 후보: {', '.join(candidates)}",
                             "   여러 개라면 Xcode > Settings > Accounts 의 사용 중인 팀과 맞는지 확인해주세요."])
            else:
                show_result(["⚠️ 후보를 찾지 못했습니다.",
                             "   Xcode에 Apple ID로 로그인해 인증서를 만든 뒤 다시 시도하거나, 직접 입력해주세요."])

        run_in_background(detect_team_id_candidates, done)

    find_team_button.config(command=on_find_team_ids)

    def on_find_installed_wda():
        udid = udid_provider() if udid_provider else None
        if not udid:
            show_result(["⚠️ 연결된 iOS 디바이스가 없습니다.",
                         "   메인 화면에서 iOS를 선택하고 '디바이스 연결'을 먼저 눌러주세요."])
            return
        find_wda_button.config(state='disabled')
        show_result([f"🔍 단말({udid})에 설치된 WDA를 찾는 중... (최대 1~2분)"])

        def done(bundle_ids, error):
            find_wda_button.config(state='normal')
            if error:
                show_result([f"⚠️ {error}"])
                return
            if not bundle_ids:
                show_result(["⚠️ 단말에서 WDA(.xctrunner) 앱을 찾지 못했습니다.",
                             "   Xcode에서 Product > Test 로 한 번 설치했는지 확인하거나, '자동 빌드' 방식을 사용하세요."])
                return
            normalized = [normalize_wda_bundle_id(b) for b in bundle_ids]
            bundle_combo['values'] = normalized
            bundle_var.set(normalized[0])
            show_result(["✅ 단말에 설치된 WDA:"] + [f"   • {b}" for b in bundle_ids] +
                        ["   (번들 ID 칸에 입력했습니다. 여러 개면 목록에서 선택하세요)"])

        run_in_background(lambda: find_installed_wda_bundle_ids(udid), done)

    find_wda_button.config(command=on_find_installed_wda)

    def on_precheck():
        precheck_button.config(state='disabled')
        show_result(["🔍 사전 점검 중..."])
        cfg = current_config()

        def work():
            return check_ios_prerequisites(cfg, is_xcuitest_installed(), get_xcuitest_version())

        def done(results, error):
            precheck_button.config(state='normal')
            if error:
                show_result([f"⚠️ 사전 점검 중 오류: {error}"])
            else:
                show_result(["📋 iOS 사전 점검 결과"] + format_prerequisite_lines(results))

        run_in_background(work, done)

    def on_save():
        cfg = current_config()
        # Team ID와 번들 ID를 모두 비워 두면 '기존(수동) 방식'으로 저장한다. (종료 시 WDA 종료 설정만 바꾸고 싶을 때)
        manual_only = not cfg['xcodeOrgId'] and not cfg['updatedWDABundleId']
        problems = [] if manual_only else validate_ios_config(cfg)
        if problems:
            messagebox.showwarning("⚠️ 입력 확인", "\n".join(problems), parent=win)
            return
        save_ios_config(cfg)
        if on_saved:
            on_saved(cfg)
        win.destroy()

    def on_clear():
        if not messagebox.askyesno("설정 지우기", "저장된 iOS 설정을 지우고 기존(수동) 방식으로 되돌릴까요?", parent=win):
            return
        save_ios_config({'wdaLaunchMode': WDA_MODE_BUILD, 'xcodeOrgId': '', 'updatedWDABundleId': ''})
        if on_saved:
            on_saved(None)
        win.destroy()

    buttons = ttk.Frame(frame)
    buttons.pack(fill=tk.X)
    precheck_button = ttk.Button(buttons, text="사전 점검", command=on_precheck)
    precheck_button.pack(side=tk.LEFT)
    ttk.Button(buttons, text="설정 지우기", command=on_clear).pack(side=tk.LEFT, padx=(8, 0))
    ttk.Button(buttons, text="취소", command=win.destroy).pack(side=tk.RIGHT)
    ttk.Button(buttons, text="저장", command=on_save).pack(side=tk.RIGHT, padx=(0, 8))

    return win
