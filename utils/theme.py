"""라이트/다크 모드에 맞는 색상 헬퍼

macOS 다크모드에서 tk.Text는 글자색(fg)을 시스템 값(흰색)으로 따라가는데,
배경(bg)만 밝은 색으로 고정해 두면 흰 글씨가 밝은 배경 위에 놓여 읽을 수 없게 된다.
배경과 글자색은 항상 짝으로 지정해야 하므로, 현재 창이 다크모드인지 감지해서 둘 다 정한다.
"""

_LIGHT = {'bg': '#f8f8f8', 'fg': '#1d1d1f', 'muted': '#6b6b6b',
          'success': '#157a32', 'error': '#d32f2f'}
_DARK = {'bg': '#1e1e1e', 'fg': '#e8e8ea', 'muted': '#9a9aa0',
         'success': '#4ade80', 'error': '#ff6b6b'}


def is_dark_mode(widget):
    """위젯이 속한 창의 배경색 밝기로 다크모드 여부를 판단한다. 판단 불가 시 라이트로 간주."""
    try:
        top = widget.winfo_toplevel()
        r, g, b = top.winfo_rgb(top.cget('background'))  # 0~65535
        return (0.299 * r + 0.587 * g + 0.114 * b) / 65535 < 0.5
    except Exception:
        return False


def palette(widget):
    return _DARK if is_dark_mode(widget) else _LIGHT


def text_colors(widget):
    """tk.Text / ScrolledText 생성 시 **로 펼쳐 쓰는 배경·글자·커서 색"""
    p = palette(widget)
    return {'bg': p['bg'], 'fg': p['fg'], 'insertbackground': p['fg']}


def muted_color(widget):
    """보조 설명(힌트) 문구 색"""
    return palette(widget)['muted']
