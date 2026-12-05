"""QSS 主题：深色 / 浅色 + 可调强调色 + 可调字号。

字号全部由设置注入（界面字体 px、结果字体 px），避免 QSS 与 setFont 互相覆盖。
"""

from __future__ import annotations


def build_stylesheet(
    theme: str,
    accent: str,
    font_px: int = 13,
    result_px: int = 72,
) -> str:
    """根据主题、强调色与字号生成 QSS 样式表。"""
    if theme == "light":
        bg = "#f3f4f8"
        panel = "#ffffff"
        text = "#1c2333"
        sub = "#6b7280"
        border = "#d9dce3"
        hover = "#e8ecf4"
        input_bg = "#ffffff"
    else:
        bg = "#171923"
        panel = "#202330"
        text = "#e6e9f2"
        sub = "#98a1b8"
        border = "#323748"
        hover = "#2a2f42"
        input_bg = "#272b3d"

    title_px = max(font_px + 8, round(font_px * 1.7))
    status_px = max(9, font_px - 1)
    pair_px = max(20, result_px // 2)

    return f"""
    QMainWindow, QDialog {{ background: {bg}; }}
    QWidget {{ color: {text}; font-size: {font_px}px; }}

    QLabel {{ color: {text}; background: transparent; }}
    QLabel#title {{ font-size: {title_px}px; font-weight: 700; }}
    QLabel#number {{ color: {accent}; font-size: {result_px}px; font-weight: 800; }}
    QLabel#pair {{ color: {sub}; font-size: {pair_px}px; font-weight: 700; }}
    QLabel#status {{ color: {sub}; font-size: {status_px}px; }}

    QPushButton {{
        background: {panel};
        color: {text};
        border: 1px solid {border};
        border-radius: 8px;
        padding: 8px 16px;
    }}
    QPushButton:hover {{ background: {hover}; }}
    QPushButton:pressed {{ background: {border}; }}
    QPushButton#primary {{
        background: {accent};
        color: #ffffff;
        border: none;
        font-weight: 700;
        padding: 10px 28px;
    }}
    QPushButton#primary:hover {{ background: {accent}; }}
    QPushButton:disabled {{ color: {sub}; }}

    QMenuBar {{ background: {panel}; border-bottom: 1px solid {border}; }}
    QMenuBar::item {{ padding: 6px 12px; background: transparent; }}
    QMenuBar::item:selected {{ background: {hover}; }}
    QMenu {{ background: {panel}; border: 1px solid {border}; }}
    QMenu::item {{ padding: 7px 26px; }}
    QMenu::item:selected {{ background: {hover}; }}

    QTabWidget::pane {{ border: 1px solid {border}; border-radius: 8px; }}
    QTabBar::tab {{
        background: transparent; padding: 8px 18px;
        border-bottom: 2px solid transparent;
    }}
    QTabBar::tab:selected {{ color: {accent}; border-bottom: 2px solid {accent}; }}

    QComboBox, QSpinBox, QDoubleSpinBox {{
        background: {input_bg};
        border: 1px solid {border};
        border-radius: 6px;
        padding: 6px 10px;
    }}
    QComboBox::drop-down {{ border: none; width: 20px; }}
    QComboBox QAbstractItemView {{
        background: {panel}; border: 1px solid {border};
        selection-background-color: {hover};
    }}

    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 16px; height: 16px;
        border: 1px solid {border}; border-radius: 4px; background: {input_bg};
    }}
    QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; }}

    QListWidget {{ background: {panel}; border: 1px solid {border}; border-radius: 8px; }}
    QListWidget::item {{ padding: 8px 10px; }}
    QListWidget::item:selected {{ background: {hover}; color: {accent}; }}

    QSlider::groove:horizontal {{ height: 6px; background: {border}; border-radius: 3px; }}
    QSlider::handle:horizontal {{
        width: 16px; margin: -5px 0; background: {accent}; border-radius: 8px;
    }}

    QToolTip {{ background: {panel}; color: {text}; border: 1px solid {border}; }}
    """
