"""QSS 主题：深色 / 浅色 + 可调强调色 + 可调字号。

字号全部由设置注入（界面字体 px、结果字体 px），避免 QSS 与 setFont 互相覆盖。
"""

from __future__ import annotations

# 每个主题的基础配色；QSS 与光效层共用同一份，避免两边颜色不一致
THEMES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#f3f4f8",
        "panel": "#ffffff",
        "text": "#1c2333",
        "sub": "#6b7280",
        "border": "#d9dce3",
        "hover": "#e8ecf4",
        "input_bg": "#ffffff",
    },
    "dark": {
        "bg": "#171923",
        "panel": "#202330",
        "text": "#e6e9f2",
        "sub": "#98a1b8",
        "border": "#323748",
        "hover": "#2a2f42",
        "input_bg": "#272b3d",
    },
}


def palette(theme: str) -> dict[str, str]:
    """返回主题配色字典；未知主题回退到深色。"""
    return dict(THEMES.get(theme, THEMES["dark"]))


def build_stylesheet(
    theme: str,
    accent: str,
    font_px: int = 13,
    result_px: int = 72,
) -> str:
    """根据主题、强调色与字号生成 QSS 样式表。"""
    colors = palette(theme)
    bg = colors["bg"]
    panel = colors["panel"]
    text = colors["text"]
    sub = colors["sub"]
    border = colors["border"]
    hover = colors["hover"]
    input_bg = colors["input_bg"]

    title_px = max(font_px + 8, round(font_px * 1.7))
    status_px = max(9, font_px - 1)
    pair_px = max(20, result_px // 2)

    return f"""
    QMainWindow, QDialog {{ background: {bg}; }}
    QWidget {{ color: {text}; font-size: {font_px}px; }}

    QLabel {{ color: {text}; background: transparent; }}
    QLabel#title {{ font-size: {title_px}px; font-weight: 700; }}
    QLabel#dialogTitle {{ font-size: {title_px}px; font-weight: 700; }}
    QLabel#sectionTitle {{ font-size: {font_px + 2}px; font-weight: 700; }}
    QLabel#fieldLabel {{ font-weight: 600; }}
    QLabel#emptyTitle {{ font-size: {font_px + 4}px; font-weight: 700; color: {text}; }}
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
    QPushButton#ghostButton {{
        background: transparent;
        color: {accent};
        border: 1px solid {border};
        padding: 6px 14px;
    }}
    QPushButton#ghostButton:hover {{ background: {hover}; border-color: {accent}; }}
    QPushButton#smallButton {{ padding: 4px 12px; border-radius: 6px; }}
    QPushButton#smallButton:hover {{ border-color: {accent}; color: {accent}; }}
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
    QCheckBox:disabled {{ color: {sub}; }}

    QLineEdit {{
        background: {input_bg};
        border: 1px solid {border};
        border-radius: 8px;
        padding: 7px 12px;
        selection-background-color: {accent};
    }}
    QLineEdit:focus {{ border: 1px solid {accent}; }}
    QLineEdit#settingsSearch {{ padding: 8px 12px; }}
    QLineEdit#searchInput {{ font-size: {font_px}px; }}

    QListWidget {{ background: {panel}; border: 1px solid {border}; border-radius: 8px; }}
    QListWidget::item {{ padding: 8px 10px; }}
    QListWidget::item:selected {{ background: {hover}; color: {accent}; }}

    QSlider::groove:horizontal {{ height: 6px; background: {border}; border-radius: 3px; }}
    QSlider::handle:horizontal {{
        width: 16px; margin: -5px 0; background: {accent}; border-radius: 8px;
    }}
    QSlider::handle:horizontal:disabled {{ background: {border}; }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QWidget#historyContent, QWidget#statsContent, QWidget#searchResults {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px 0 2px 2px; }}
    QScrollBar::handle:vertical {{
        background: {border}; min-height: 32px; border-radius: 4px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {accent}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px 0 0 2px; }}
    QScrollBar::handle:horizontal {{
        background: {border}; min-width: 32px; border-radius: 4px;
    }}
    QScrollBar::handle:horizontal:hover {{ background: {accent}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

    QFrame#separator {{ background: {border}; border: none; max-height: 1px; }}

    QFrame#statCard {{
        background: {panel};
        border: 1px solid {border};
        border-radius: 10px;
    }}
    QLabel#statCardCaption {{ color: {sub}; font-size: {status_px}px; }}
    QLabel#statCardValue {{ font-size: {font_px + 10}px; font-weight: 700; }}
    QLabel#statCardSub {{ color: {sub}; font-size: {status_px}px; }}

    QFrame#searchResultRow {{
        background: {panel};
        border: 1px solid {border};
        border-radius: 10px;
    }}
    QFrame#searchResultRow:hover {{ border-color: {accent}; }}
    QLabel#searchResultTitle {{ font-weight: 600; }}
    QLabel#searchSuggest {{ color: {accent}; font-weight: 600; font-size: {status_px}px; }}

    QFrame#historyRow {{
        background: {panel};
        border: 1px solid {border};
        border-radius: 10px;
    }}
    QFrame#historyRow:hover {{ border-color: {accent}; }}
    QFrame#historyRow[selected="true"] {{ border: 1px solid {accent}; background: {hover}; }}
    QLabel#historyIndex {{
        color: {sub};
        font-family: Consolas, "Cascadia Mono", monospace;
        font-size: {status_px}px;
    }}
    QLabel#historyChip {{
        background: {hover};
        border: 1px solid {border};
        border-radius: 10px;
        padding: 2px 10px;
        font-size: {font_px + 2}px;
        font-weight: 700;
    }}
    QLabel#historyPair {{
        color: {accent};
        background: transparent;
        border: none;
        padding: 0 1px;
        font-size: {font_px + 2}px;
        font-weight: 700;
    }}
    QLabel#historyTag {{
        background: {accent};
        color: #ffffff;
        border-radius: 8px;
        padding: 1px 8px;
        font-size: {status_px}px;
        font-weight: 700;
    }}
    QLabel#historyStamp {{ color: {sub}; font-size: {status_px}px; }}

    QToolTip {{ background: {panel}; color: {text}; border: 1px solid {border}; }}
    """
