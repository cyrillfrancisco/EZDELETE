#!/usr/bin/env python3
"""
EZDELETE - Crystal Glass Edition
Tinder-style media deleter with a frosted-glass / glassmorphism theme
and a built-in step-by-step guide.

Swipe left to delete, right to keep. Files go to the Recycle Bin.
"""

import sys
import math
import wave
import struct
import tempfile
from pathlib import Path
from dataclasses import dataclass

try:
    from PIL import Image
    import pillow_heif
    pillow_heif.register_heif_opener()
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    from send2trash import send2trash
    HAS_SEND2TRASH = True
except ImportError:
    HAS_SEND2TRASH = False

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QMessageBox, QProgressBar,
    QSizePolicy, QGraphicsOpacityEffect, QStackedWidget, QFrame,
    QGraphicsDropShadowEffect, QDialog,
)
from PyQt6.QtCore import (
    Qt, QTimer, QPoint, QRect, QRectF, pyqtSignal,
    QPropertyAnimation, QEasingCurve, QPointF,
)
from PyQt6.QtGui import (
    QPixmap, QPainter, QColor, QFont, QPainterPath,
    QMouseEvent, QShortcut, QKeySequence, QFontDatabase,
    QLinearGradient, QBrush, QRadialGradient, QEnterEvent,
)
from PyQt6.QtMultimedia import QSoundEffect
from PyQt6.QtCore import QUrl


# ═════════════════════════════════════════════════════════════════════════
# DESIGN TOKENS — Crystal Glass / Glassmorphism
# ═════════════════════════════════════════════════════════════════════════

# Base (deep, dark gradient background — semi-transparent for frosted glass)
INK          = "#0b0f19"   # deep near-black blue base
INK_SECOND   = "#121826"   # slightly lighter for gradient
BG_ALPHA_TOP = 220         # ~86% opaque — desktop faintly shows through
BG_ALPHA_BOT = 232

# Glass surfaces (semi-transparent = frosted look)
GLASS_SURFACE      = "rgba(255, 255, 255, 0.07)"   # frosted panel
GLASS_SURFACE_HOVER = "rgba(255, 255, 255, 0.12)"
GLASS_BORDER       = "rgba(255, 255, 255, 0.16)"   # thin glass edge
GLASS_BORDER_BRIGHT = "rgba(255, 255, 255, 0.32)"
GLASS_TEXT         = "#e8eaf6"                     # soft white text
GLASS_MUTED        = "#94a3b8"                     # slate-muted text
GLASS_SHINE        = ("qlineargradient(x1:0, y1:0, x2:0, y2:1, "
                      "stop:0 rgba(255,255,255,0.10), stop:1 rgba(255,255,255,0.03))")

# Semantic accents (glass-tinted)
DELETE          = "#ef4444"
DELETE_HOVER    = "#f87171"
DELETE_PRESS    = "#dc2626"

KEEP            = "#10b981"
KEEP_HOVER      = "#34d399"
KEEP_PRESS      = "#059669"

ACCENT          = "#8b5cf6"      # crystal purple
ACCENT_HOVER    = "#a78bfa"
ACCENT_PRESS    = "#7c3aed"
ACCENT_GLOW     = "rgba(139, 92, 246, 0.35)"

# Spacing (8px base)
SPACE_1 = 4
SPACE_2 = 8
SPACE_3 = 12
SPACE_4 = 16
SPACE_5 = 24
SPACE_6 = 32
SPACE_7 = 48
SPACE_8 = 64

# Border radius — rounder, softer, less boxy
RADIUS_SM = 16
RADIUS_MD = 26
RADIUS_LG = 38
RADIUS_FULL = 9999

# Fonts
DISPLAY_FONT = "Segoe UI"
BODY_FONT = "Segoe UI"

# Global sound engine (initialised in main())
SOUND = None

W_LIGHT = 300
W_REGULAR = 400
W_MEDIUM = 500
W_SEMIBOLD = 600
W_BOLD = 700


# ═════════════════════════════════════════════════════════════════════════
# FONT LOADING
# ═════════════════════════════════════════════════════════════════════════

def load_fonts():
    """Load bundled fonts if present; otherwise use system fallbacks."""
    global DISPLAY_FONT, BODY_FONT
    base = Path(__file__).parent / "fonts"

    if base.exists():
        for font_file in sorted(base.glob("*.ttf")) + sorted(base.glob("*.ttc")):
            font_id = QFontDatabase.addApplicationFont(str(font_file))
            if font_id != -1:
                families = QFontDatabase.applicationFontFamilies(font_id)
                for fam in families:
                    low = fam.lower()
                    if ("space" in low or "grotesk" in low) and DISPLAY_FONT == "Segoe UI":
                        DISPLAY_FONT = fam
                    elif ("dm" in low or "sans" in low) and BODY_FONT == "Segoe UI":
                        BODY_FONT = fam


def get_font(size: int, weight: int = W_REGULAR, display: bool = False) -> QFont:
    fam = DISPLAY_FONT if display else BODY_FONT
    f = QFont(fam, size)
    f.setWeight(weight)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return f


# ═════════════════════════════════════════════════════════════════════════
# SOUND ENGINE — generated theme sounds, no external assets needed
# ═════════════════════════════════════════════════════════════════════════

class SoundManager:
    """Generates tiny WAV tones at runtime and plays them via QSoundEffect."""

    SPECS = {
        "hover":   ([880],           0.045, 0.22),
        "delete":  ([420, 280],      0.110, 0.30),
        "keep":    ([600, 900],      0.110, 0.28),
        "undo":    ([760, 520],      0.110, 0.26),
        "confirm": ([660, 990],      0.200, 0.34),
        "nothing": ([220],           0.090, 0.22),
        "exit":    ([520, 300],      0.140, 0.26),
        "start":   ([440, 660, 880], 0.220, 0.30),
    }

    def __init__(self):
        self._dir = Path(tempfile.gettempdir()) / "ezdelete_sounds"
        self._dir.mkdir(exist_ok=True)
        self._effects = {}
        self.enabled = True
        self._build()

    def _build(self):
        rate = 22050
        for name, (freqs, duration, vol) in self.SPECS.items():
            path = self._dir / f"{name}.wav"
            n = int(rate * duration)
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                frames = bytearray()
                for i in range(n):
                    t = i / rate
                    if len(freqs) == 1:
                        f = freqs[0]
                    else:
                        p = i / max(1, n - 1) * (len(freqs) - 1)
                        k = min(int(p), len(freqs) - 2)
                        f = freqs[k] + (freqs[k + 1] - freqs[k]) * (p - k)
                    attack = min(1.0, i / (rate * 0.008))
                    decay = (1.0 - i / n) ** 1.4
                    value = int(32767 * vol * attack * decay * math.sin(2 * math.pi * f * t))
                    frames += struct.pack("<h", value)
                w.writeframes(bytes(frames))

            eff = QSoundEffect()
            eff.setSource(QUrl.fromLocalFile(str(path)))
            eff.setVolume(0.55)
            self._effects[name] = eff

    def play(self, name: str):
        if not self.enabled or name not in self._effects:
            return
        eff = self._effects[name]
        eff.stop()
        eff.play()


def sfx(name: str):
    """Play a theme sound if the engine is ready."""
    if SOUND is not None:
        SOUND.play(name)


# ═════════════════════════════════════════════════════════════════════════
# DATA MODELS
# ═════════════════════════════════════════════════════════════════════════

@dataclass
class MediaFile:
    path: Path
    is_video: bool = False

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def size_mb(self) -> float:
        try:
            return self.path.stat().st_size / (1024 * 1024)
        except Exception:
            return 0.0


# ═════════════════════════════════════════════════════════════════════════
# GLASS HELPERS
# ═════════════════════════════════════════════════════════════════════════

def add_glass_shadow(widget: QWidget, blur: int = 30, offset_y: int = 10, alpha: int = 90):
    """Attach a soft drop shadow for glass depth."""
    shadow = QGraphicsDropShadowEffect()
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, offset_y)
    shadow.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(shadow)


def glass_panel_style(bg: str = GLASS_SHINE, border: str = GLASS_BORDER,
                      radius: int = RADIUS_MD, border_width: int = 1) -> str:
    return f"""
        QFrame {{
            background: {bg};
            border: {border_width}px solid {border};
            border-radius: {radius}px;
        }}
    """


# ═════════════════════════════════════════════════════════════════════════
# BACKGROUND — animated gradient for the main window
# ═════════════════════════════════════════════════════════════════════════

class CrystalBackground(QWidget):
    """Subtle animated gradient background with soft light orbs."""

    def __init__(self):
        super().__init__()
        self._offset = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)  # smooth drift

    def _tick(self):
        self._offset = (self._offset + 0.25) % 360.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Base gradient — semi-transparent so the desktop faintly shows through
        top = QColor(INK)
        top.setAlpha(BG_ALPHA_TOP)
        bottom = QColor(INK_SECOND)
        bottom.setAlpha(BG_ALPHA_BOT)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0, top)
        grad.setColorAt(1, bottom)
        p.fillRect(self.rect(), QBrush(grad))

        # Soft crystal light orbs (drift slowly)
        w, h = self.width(), self.height()
        cx = w * 0.5 + 120 * math.sin(math.radians(self._offset))
        cy = h * 0.4 + 60 * math.cos(math.radians(self._offset * 0.7))

        orb = QRadialGradient(QPointF(cx, cy), 260)
        orb.setColorAt(0, QColor(139, 92, 246, 18))
        orb.setColorAt(0.45, QColor(139, 92, 246, 6))
        orb.setColorAt(1, QColor(139, 92, 246, 0))
        p.setBrush(QBrush(orb))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), 260, 260)

        orb2 = QRadialGradient(QPointF(w * 0.85, h * 0.85), 220)
        orb2.setColorAt(0, QColor(16, 185, 129, 12))
        orb2.setColorAt(0.5, QColor(16, 185, 129, 3))
        orb2.setColorAt(1, QColor(16, 185, 129, 0))
        p.setBrush(QBrush(orb2))
        p.drawEllipse(QPointF(w * 0.85, h * 0.85), 220, 220)


# ═════════════════════════════════════════════════════════════════════════
# COMPONENTS
# ═════════════════════════════════════════════════════════════════════════

class GlassButton(QPushButton):
    """Glass-styled action button with hover sound."""
    def __init__(self, text: str, kind: str = "accent", width: int = None,
                 height: int = 50, font_size: int = 15, weight: int = W_SEMIBOLD):
        super().__init__(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._kind = kind
        self.setFixedHeight(height)
        self.setFont(get_font(font_size, weight, display=True))
        if width:
            self.setFixedWidth(width)
        else:
            self.setMinimumWidth(130)
        self._apply_style()

    def enterEvent(self, e: QEnterEvent):
        sfx("hover")
        super().enterEvent(e)

    def _apply_style(self):
        border = "none"
        if self._kind == "delete":
            bg, hover, press, fg = DELETE, DELETE_HOVER, DELETE_PRESS, "#ffffff"
        elif self._kind == "keep":
            bg, hover, press, fg = KEEP, KEEP_HOVER, KEEP_PRESS, "#ffffff"
        elif self._kind == "ghost":
            bg, hover, press, fg = GLASS_SURFACE, GLASS_SURFACE_HOVER, GLASS_BORDER, GLASS_TEXT
            border = f"1px solid {GLASS_BORDER}"
        else:  # accent
            bg, hover, press, fg = ACCENT, ACCENT_HOVER, ACCENT_PRESS, "#ffffff"

        if self._kind == "ghost":
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {bg};
                    color: {fg};
                    border: {border};
                    border-radius: {RADIUS_SM}px;
                    padding: 0 {SPACE_5}px;
                }}
                QPushButton:hover {{
                    background: {hover};
                    border-color: {GLASS_BORDER_BRIGHT};
                }}
                QPushButton:pressed {{
                    background: {press};
                }}
                QPushButton:disabled {{
                    background: {GLASS_SURFACE};
                    color: {GLASS_MUTED};
                    border: 1px solid rgba(255,255,255,0.06);
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {bg};
                    color: {fg};
                    border: {border};
                    border-radius: {RADIUS_SM}px;
                    padding: 0 {SPACE_5}px;
                }}
                QPushButton:hover {{
                    background: {hover};
                }}
                QPushButton:pressed {{
                    background: {press};
                }}
                QPushButton:disabled {{
                    background: rgba(255,255,255,0.06);
                    color: {GLASS_MUTED};
                }}
            """)


class HoldButton(GlassButton):
    """Glass button that fires on press and auto-repeats while held down.

    Lets you keep a finger (or mouse) on Delete / Keep / Undo to fly through
    files without clicking each one.
    """

    def __init__(self, *args, repeat_delay: int = 380, repeat_interval: int = 130, **kwargs):
        super().__init__(*args, **kwargs)
        self._holding = False
        self._delay_timer = QTimer(self)
        self._delay_timer.setSingleShot(True)
        self._delay_timer.setInterval(repeat_delay)
        self._delay_timer.timeout.connect(self._begin_repeat)
        self._repeat_timer = QTimer(self)
        self._repeat_timer.setInterval(repeat_interval)
        self._repeat_timer.timeout.connect(self._fire)

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.setDown(True)
            self._holding = True
            self._fire()               # instant feedback on press
            self._delay_timer.start()  # then auto-repeat after the delay
            e.accept()

    def mouseReleaseEvent(self, e: QMouseEvent):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setDown(False)
            self._holding = False
            self._delay_timer.stop()
            self._repeat_timer.stop()
            e.accept()

    def _begin_repeat(self):
        if self._holding:
            self._repeat_timer.start()

    def _fire(self):
        if self._holding and self.isEnabled():
            self.clicked.emit()


class FolderButton(QPushButton):
    def __init__(self, text: str = "Choose Folder"):
        super().__init__(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(44)
        self.setFont(get_font(14, W_MEDIUM, display=False))
        self.setStyleSheet(f"""
            QPushButton {{
                background: {GLASS_SURFACE};
                color: {GLASS_TEXT};
                border: 1px solid {GLASS_BORDER};
                border-radius: {RADIUS_SM}px;
                padding: 0 {SPACE_4}px;
            }}
            QPushButton:hover {{
                background: {GLASS_SURFACE_HOVER};
                border-color: {GLASS_BORDER_BRIGHT};
            }}
            QPushButton:pressed {{
                background: {GLASS_BORDER};
            }}
        """)

    def enterEvent(self, e: QEnterEvent):
        sfx("hover")
        super().enterEvent(e)


class StatLabel(QLabel):
    def __init__(self):
        super().__init__()
        self.setFont(get_font(13, W_REGULAR, display=False))
        self.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent;")
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


class GuideStep(QFrame):
    """A compact step row in the step-by-step guide."""
    def __init__(self, number: int, icon: str, title: str, desc: str):
        super().__init__()
        self.setFixedHeight(102)
        self.setStyleSheet(glass_panel_style(bg="rgba(255, 255, 255, 0.05)",
                                              border="rgba(255, 255, 255, 0.10)",
                                              radius=RADIUS_SM))

        layout = QHBoxLayout(self)
        layout.setSpacing(SPACE_4)
        layout.setContentsMargins(SPACE_4, SPACE_3, SPACE_4, SPACE_3)
        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        # Number badge + icon
        num = QLabel(str(number))
        num.setFixedSize(36, 36)
        num.setFont(get_font(18, W_BOLD, display=True))
        num.setStyleSheet(f"""
            QLabel {{
                color: #ffffff;
                background: {ACCENT};
                border-radius: 18px;
                qproperty-alignment: AlignCenter;
            }}
        """)
        num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(num)

        icon_lbl = QLabel(icon)
        icon_lbl.setFixedWidth(44)
        icon_lbl.setFont(get_font(26))
        icon_lbl.setStyleSheet("background: transparent; border: none;")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_lbl)

        # Title + description
        text_layout = QVBoxLayout()
        text_layout.setSpacing(SPACE_1)
        text_layout.setContentsMargins(0, 0, 0, 0)

        title_lbl = QLabel(title)
        title_lbl.setFont(get_font(15, W_SEMIBOLD, display=True))
        title_lbl.setStyleSheet(f"color: {GLASS_TEXT}; background: transparent; border: none;")
        text_layout.addWidget(title_lbl)

        desc_lbl = QLabel(desc)
        desc_lbl.setFont(get_font(12, W_REGULAR, display=False))
        desc_lbl.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent; border: none;")
        desc_lbl.setWordWrap(True)
        text_layout.addWidget(desc_lbl)

        layout.addLayout(text_layout, 1)


class GuideDialog(QDialog):
    """Step-by-step onboarding wizard — convenient and clear."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("How EZDELETE works")
        self.setFixedSize(640, 720)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._setup_ui()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Glass card — dark frosted with bright edge
        card = QFrame()
        card.setFixedSize(600, 680)
        card.setStyleSheet(glass_panel_style(bg="rgba(18, 24, 38, 0.96)",
                                              border="rgba(255, 255, 255, 0.18)",
                                              radius=RADIUS_LG))
        add_glass_shadow(card, blur=36, offset_y=16, alpha=120)

        card_layout = QVBoxLayout(card)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.setSpacing(SPACE_5)
        card_layout.setContentsMargins(SPACE_6, SPACE_5, SPACE_6, SPACE_5)

        # Header
        header = QLabel("Quick Guide")
        header.setFont(get_font(30, W_BOLD, display=True))
        header.setStyleSheet(f"color: {GLASS_TEXT}; background: transparent; border: none;")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(header)

        sub = QLabel("Four steps to clean up your media folder")
        sub.setFont(get_font(14, W_REGULAR, display=False))
        sub.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent; border: none;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(sub)

        card_layout.addSpacing(SPACE_3)

        # All steps visible at once — no scrolling needed
        steps = [
            (1, "📁", "Pick your folder",
             "Choose the folder with your photos and videos. We'll scan it and show them one by one."),
            (2, "← →", "Swipe or click",
             "Swipe left (or press ← / click DELETE) to send a file to the bin. Swipe right (→ / KEEP) to skip it."),
            (3, "✅", "Confirm deletion",
             "Deleted files wait in a pending list. Click Confirm when ready — they go to the Recycle Bin."),
            (4, "↩", "Undo anytime",
             "Changed your mind? Press Ctrl+Z or click Undo to restore the last file before confirming."),
        ]

        for number, icon, title, desc in steps:
            card_layout.addWidget(GuideStep(number, icon, title, desc))

        # Close button
        close_btn = GlassButton("Got it", kind="accent", width=140, height=44)
        close_btn.clicked.connect(lambda: (sfx("keep"), self.accept()))
        card_layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignCenter)

        outer.addWidget(card)


# ═════════════════════════════════════════════════════════════════════════
# MEDIA VIEWER
# ═════════════════════════════════════════════════════════════════════════

class MediaViewer(QWidget):
    """Center-stage media viewer with physics-based swipe."""
    swipe_left = pyqtSignal()   # Delete
    swipe_right = pyqtSignal()  # Keep

    def __init__(self):
        super().__init__()
        self.setMinimumSize(520, 420)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.pixmap = None
        self.offset = QPoint(0, 0)
        self.rotation = 0.0
        self.is_dragging = False
        self.drag_start = QPoint(0, 0)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        # Glass frame around the viewer
        self.setStyleSheet(f"""
            QWidget {{
                background: {GLASS_SURFACE};
                border: 1px solid {GLASS_BORDER};
                border-radius: {RADIUS_LG}px;
            }}
        """)

    def load(self, media: MediaFile):
        self.offset = QPoint(0, 0)
        self.rotation = 0.0
        pm = QPixmap(str(media.path))
        if pm.isNull() and HAS_PIL:
            try:
                im = Image.open(str(media.path))
                if im.mode not in ('RGB', 'RGBA'):
                    im = im.convert('RGB')
                from PIL.ImageQt import ImageQt
                pm = QPixmap.fromImage(ImageQt(im))
            except Exception:
                pass
        if pm.isNull():
            # Video or unsupported file — show a placeholder
            pm = QPixmap(600, 480)
            pm.fill(QColor("#0b0f19"))
        self.pixmap = pm
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # Rounded clip
        rect = QRect(0, 0, self.width(), self.height())
        path = QPainterPath()
        path.addRoundedRect(QRectF(rect), RADIUS_LG, RADIUS_LG)
        p.setClipPath(path)

        p.fillRect(rect, QColor("#0b0f19"))

        if not self.pixmap or self.pixmap.isNull():
            p.setFont(get_font(20, W_MEDIUM, display=False))
            p.setPen(QColor(GLASS_MUTED))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "No media to show")
            p.resetTransform()
            return

        sz = self.pixmap.size()
        max_w = self.width() - 60
        max_h = self.height() - 60
        sz.scale(max_w, max_h, Qt.AspectRatioMode.KeepAspectRatio)

        center = self.rect().center()
        p.save()
        p.translate(center + self.offset)
        p.rotate(self.rotation)
        p.translate(-sz.width() / 2, -sz.height() / 2)

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, sz.width(), sz.height()), 14, 14)
        p.setClipPath(clip)
        p.drawPixmap(QRect(0, 0, sz.width(), sz.height()), self.pixmap)
        p.restore()  # restores transform AND clip so swipe labels can bleed off edges

        # Swipe hint overlay — big DELETE / KEEP text bleeding off the edges
        if self.is_dragging and self.pixmap and not self.pixmap.isNull():
            self._draw_swipe_hints(p)

    def _draw_swipe_hints(self, p: QPainter):
        """Draw big DELETE / KEEP labels bleeding off the edges during a drag."""
        if self.offset.x() < -20:
            progress = min(1.0, abs(self.offset.x()) / 180)
            alpha = int(255 * progress)
            c = QColor(DELETE)
            c.setAlpha(alpha)
            p.setPen(c)
            p.setFont(get_font(52, W_BOLD, display=True))
            # Starts slightly off the left edge → bleeds in
            rect = QRect(-30, 0, self.width(), self.height())
            p.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "DELETE")

        if self.offset.x() > 20:
            progress = min(1.0, self.offset.x() / 180)
            alpha = int(255 * progress)
            c = QColor(KEEP)
            c.setAlpha(alpha)
            p.setPen(c)
            p.setFont(get_font(52, W_BOLD, display=True))
            # Ends slightly off the right edge → bleeds out
            rect = QRect(0, 0, self.width() + 30, self.height())
            p.drawText(rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "KEEP")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.pixmap and not self.pixmap.isNull():
            self.drag_start = e.position().toPoint()
            self.is_dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.is_dragging:
            self.offset = e.position().toPoint() - self.drag_start
            self.rotation = max(-15.0, min(15.0, self.offset.x() / 18.0))
            self.update()

    def mouseReleaseEvent(self, e):
        if self.is_dragging:
            self.is_dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            threshold = 120
            if self.offset.x() < -threshold:
                self.swipe_left.emit()
            elif self.offset.x() > threshold:
                self.swipe_right.emit()
            self.offset = QPoint(0, 0)
            self.rotation = 0.0
            self.update()


# ═════════════════════════════════════════════════════════════════════════
# WELCOME SCREEN — with built-in step-by-step guide
# ═════════════════════════════════════════════════════════════════════════

class WelcomeScreen(QWidget):
    start_requested = pyqtSignal()
    guide_requested = pyqtSignal()

    def __init__(self, parent_window=None):
        super().__init__()
        self.parent_window = parent_window
        self.setStyleSheet("QWidget { background: transparent; }")
        self._animations = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setSpacing(SPACE_5)
        layout.setContentsMargins(SPACE_7, SPACE_6, SPACE_7, SPACE_6)

        # Top-right exit
        top = QHBoxLayout()
        top.addStretch()
        self.exit_btn = GlassButton("Exit", kind="ghost", width=76, height=34,
                                    font_size=12, weight=W_MEDIUM)
        if self.parent_window:
            self.exit_btn.clicked.connect(self.parent_window.exit_app)
        else:
            self.exit_btn.clicked.connect(self.window().close)
        top.addWidget(self.exit_btn)
        layout.addLayout(top)

        layout.addSpacing(SPACE_2)

        # Title
        self.title = QLabel("EZDELETE")
        self.title.setFont(get_font(72, W_BOLD, display=True))
        self.title.setStyleSheet(f"color: {GLASS_TEXT}; background: transparent; border: none;")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)

        # Subtitle
        self.subtitle = QLabel("Swipe through your media.\nFast. Tactile. Satisfying.")
        self.subtitle.setFont(get_font(19, W_REGULAR, display=False))
        self.subtitle.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent; border: none;")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.subtitle)

        layout.addSpacing(SPACE_6)

        # Quick guide button (convenient)
        self.guide_btn = GlassButton("How it works", kind="ghost", width=180, height=42,
                                     font_size=13, weight=W_MEDIUM)
        self.guide_btn.clicked.connect(self.guide_requested.emit)
        layout.addWidget(self.guide_btn, 0, Qt.AlignmentFlag.AlignCenter)

        layout.addSpacing(SPACE_5)

        # Hint cards row — big arrows with descriptions (restored feature)
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(SPACE_5)
        cards_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card_delete = self._make_hint_card("←", "DELETE", "Send to Recycle Bin", DELETE)
        self.card_center = self._make_hint_card("📷", "BROWSE", "Swipe or click buttons", ACCENT)
        self.card_keep = self._make_hint_card("→", "KEEP", "Skip to next", KEEP)

        cards_layout.addWidget(self.card_delete)
        cards_layout.addWidget(self.card_center)
        cards_layout.addWidget(self.card_keep)
        layout.addLayout(cards_layout)

        layout.addSpacing(SPACE_8 * 2)

        # Keyboard hint
        self.keys_hint = QLabel("← Delete   → Keep   Ctrl+Z Undo   Esc Quit")
        self.keys_hint.setFont(get_font(12, W_MEDIUM, display=False))
        self.keys_hint.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent; border: none;")
        self.keys_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.keys_hint)

        layout.addSpacing(SPACE_6)

        # Get Started
        self.start_btn = GlassButton("Get Started", kind="keep", width=260, height=56)
        self.start_btn.clicked.connect(self.start_requested.emit)
        layout.addWidget(self.start_btn, 0, Qt.AlignmentFlag.AlignCenter)

        layout.addSpacing(SPACE_6)

        # Footer
        self.footer = QLabel("Files go to the Recycle Bin — recoverable until you empty it.")
        self.footer.setFont(get_font(12, W_REGULAR, display=False))
        self.footer.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent; border: none;")
        self.footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.footer)

        # Entrance animation
        for w in [self.title, self.subtitle, self.guide_btn, self.card_delete,
                  self.card_center, self.card_keep, self.keys_hint, self.start_btn, self.footer]:
            eff = QGraphicsOpacityEffect(w)
            w.setGraphicsEffect(eff)
            eff.setOpacity(0.0)

        self._anim_played = False

    def _make_hint_card(self, icon: str, title: str, desc: str, color: str) -> QFrame:
        card = QFrame()
        card.setFixedSize(220, 200)
        card.setStyleSheet(glass_panel_style(bg="rgba(255,255,255,0.05)",
                                              border="rgba(255,255,255,0.12)", radius=RADIUS_MD))
        add_glass_shadow(card, blur=22, offset_y=8, alpha=60)

        lay = QVBoxLayout(card)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(SPACE_3)
        lay.setContentsMargins(SPACE_5, SPACE_5, SPACE_5, SPACE_5)

        ic = QLabel(icon)
        ic.setFont(get_font(58, W_BOLD, display=True))
        ic.setStyleSheet(f"color: {color}; background: transparent; border: none;")
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(ic)

        ttl = QLabel(title)
        ttl.setFont(get_font(18, W_SEMIBOLD, display=True))
        ttl.setStyleSheet(f"color: {color}; background: transparent; border: none;")
        ttl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(ttl)

        dsc = QLabel(desc)
        dsc.setFont(get_font(13, W_REGULAR, display=False))
        dsc.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent; border: none;")
        dsc.setWordWrap(True)
        dsc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(dsc)

        return card

    def showEvent(self, e):
        super().showEvent(e)
        if not self._anim_played:
            self._anim_played = True
            self._play_entrance()

    def _play_entrance(self):
        widgets = [
            (self.title, 0),
            (self.subtitle, 80),
            (self.guide_btn, 140),
            (self.card_delete, 200),
            (self.card_center, 240),
            (self.card_keep, 280),
            (self.keys_hint, 320),
            (self.start_btn, 380),
            (self.footer, 440),
        ]
        for widget, delay in widgets:
            eff = widget.graphicsEffect()
            if eff:
                anim = QPropertyAnimation(eff, b"opacity")
                anim.setDuration(450)
                anim.setStartValue(0.0)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                self._animations.append(anim)  # keep reference so it isn't garbage-collected
                if delay > 0:
                    QTimer.singleShot(delay, anim.start)
                else:
                    anim.start()


# ═════════════════════════════════════════════════════════════════════════
# MAIN SCREEN
# ═════════════════════════════════════════════════════════════════════════

class MainScreen(QWidget):
    def __init__(self, parent_window):
        super().__init__()
        self.setStyleSheet("QWidget { background: transparent; }")
        self.parent_window = parent_window
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_6, SPACE_6, SPACE_6, SPACE_6)
        layout.setSpacing(SPACE_5)

        # ── Top bar: folder + progress ──
        top_bar = QHBoxLayout()
        top_bar.setSpacing(SPACE_4)

        self.folder_label = QLabel("No folder chosen")
        self.folder_label.setFont(get_font(15, W_MEDIUM, display=False))
        self.folder_label.setStyleSheet(f"color: {GLASS_MUTED}; background: transparent; border: none;")
        top_bar.addWidget(self.folder_label, 1)

        self.folder_btn = FolderButton("Choose Folder")
        self.folder_btn.clicked.connect(self.parent_window.pick_folder)
        top_bar.addWidget(self.folder_btn)

        self.exit_btn = GlassButton("Exit", kind="ghost", width=76, height=44,
                                    font_size=13, weight=W_MEDIUM)
        self.exit_btn.clicked.connect(self.parent_window.exit_app)
        top_bar.addWidget(self.exit_btn)

        layout.addLayout(top_bar)

        # Progress bar (glass style)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(5)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background: rgba(255,255,255,0.08);
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {ACCENT}, stop:1 {KEEP});
                border-radius: 3px;
            }}
        """)
        layout.addWidget(self.progress)

        # ── Media viewer ──
        self.viewer = MediaViewer()
        self.viewer.swipe_left.connect(self.parent_window.on_delete)
        self.viewer.swipe_right.connect(self.parent_window.on_keep)
        layout.addWidget(self.viewer, 1)

        # ── Stats ──
        self.stats = StatLabel()
        layout.addWidget(self.stats)

        # ── Control buttons ──
        controls = QHBoxLayout()
        controls.setSpacing(SPACE_3)
        controls.addStretch()

        # Hold-to-repeat: keep the button pressed to fly through files
        self.btn_delete = HoldButton("Delete", kind="delete", height=50)
        self.btn_delete.clicked.connect(self.parent_window.on_delete)

        self.btn_keep = HoldButton("Keep", kind="keep", height=50)
        self.btn_keep.clicked.connect(self.parent_window.on_keep)

        self.btn_undo = HoldButton("Undo", kind="ghost", height=44, font_size=13)
        self.btn_undo.clicked.connect(self.parent_window.on_undo)

        self.btn_confirm = GlassButton("Confirm", kind="delete", height=44, font_size=13)
        self.btn_confirm.clicked.connect(self.parent_window.on_confirm)
        self.btn_confirm.setEnabled(False)
        self.btn_confirm.hide()

        controls.addWidget(self.btn_delete)
        controls.addWidget(self.btn_keep)
        controls.addWidget(self.btn_undo)
        controls.addWidget(self.btn_confirm)
        controls.addStretch()

        layout.addLayout(controls)


# ═════════════════════════════════════════════════════════════════════════
# MAIN WINDOW
# ═════════════════════════════════════════════════════════════════════════

class EZDelete(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EZDELETE")
        self.resize(1100, 850)
        self.setMinimumSize(850, 650)

        # Frameless + translucent window for a real frosted-glass feel
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)

        # Data
        self.files = []
        self.idx = 0
        self.pending = []
        self.history = []

        # Central gradient background (opaque, self-contained glass look)
        self.background = CrystalBackground()
        self.setCentralWidget(self.background)
        central_layout = QVBoxLayout(self.background)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)

        # Stacked widget sits on top of the gradient — must be transparent
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("QStackedWidget { background: transparent; }")
        central_layout.addWidget(self.stack)

        # Window drag (frameless)
        self._drag_pos = None

        # Screens
        self.welcome = WelcomeScreen(self)
        self.welcome.start_requested.connect(self.show_main)
        self.welcome.guide_requested.connect(self.show_guide)
        self.stack.addWidget(self.welcome)

        self.main_screen = MainScreen(self)
        self.stack.addWidget(self.main_screen)

        # Shortcuts
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, self.on_delete)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, self.on_keep)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self.close)
        QShortcut(QKeySequence(Qt.Key.Key_Z | Qt.KeyboardModifier.ControlModifier), self, self.on_undo)

    # ── Frameless window dragging ──
    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            e.accept()

    def mouseMoveEvent(self, e: QMouseEvent):
        if self._drag_pos is not None:
            self.move(e.globalPosition().toPoint() - self._drag_pos)
            e.accept()

    def mouseReleaseEvent(self, e: QMouseEvent):
        self._drag_pos = None

    # ── Navigation ──
    def exit_app(self):
        sfx("exit")
        QTimer.singleShot(180, self.close)

    def show_main(self):
        sfx("start")
        self.stack.setCurrentIndex(1)
        if not self.files:
            self.pick_folder()

    def show_guide(self):
        dlg = GuideDialog(self)
        dlg.exec()

    def flash_message(self, text: str, duration: int = 2200):
        """Temporary status message, then restore the normal stats line."""
        self.main_screen.stats.setText(text)
        QTimer.singleShot(duration, self.refresh)

    # ── Folder handling ──
    def pick_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Choose Folder")
        if path:
            self.load_folder(Path(path))

    def load_folder(self, folder: Path):
        self.main_screen.folder_label.setText(folder.name)
        exts = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.heic', '.heif',
                '.mp4', '.mov', '.avi', '.mkv', '.bmp', '.tiff'}
        video_exts = {'.mp4', '.mov', '.avi', '.mkv'}
        self.files = []
        for p in folder.rglob("*"):
            if p.is_file() and p.suffix.lower() in exts:
                self.files.append(MediaFile(p, is_video=(p.suffix.lower() in video_exts)))
        self.files.sort(key=lambda x: x.name.lower())
        self.idx = 0
        self.history = []
        self.pending = []
        self.refresh()

    # ── Actions ──
    def on_delete(self):
        if self.idx >= len(self.files):
            sfx("nothing")
            return
        m = self.files[self.idx]
        self.pending.append(m)
        self.history.append(("del", m))
        self.main_screen.btn_confirm.setEnabled(True)
        self.main_screen.btn_confirm.show()
        self.idx += 1
        sfx("delete")
        self.refresh()

    def on_keep(self):
        if self.idx >= len(self.files):
            sfx("nothing")
            return
        self.history.append(("keep", self.files[self.idx]))
        self.idx += 1
        sfx("keep")
        self.refresh()

    def on_undo(self):
        # Nothing to undo (e.g. right after confirming) — tell the user instead
        # of silently jumping back to a blank / already-deleted file.
        if not self.history:
            sfx("nothing")
            self.flash_message("Heads up — nothing to undo right now.")
            return
        act, m = self.history.pop()
        if act == "del" and m in self.pending:
            self.pending.remove(m)
        self.idx -= 1
        if self.idx < 0:
            self.idx = 0
        self.main_screen.btn_confirm.setEnabled(len(self.pending) > 0)
        if not self.pending:
            self.main_screen.btn_confirm.hide()
        sfx("undo")
        self.refresh()

    def on_confirm(self):
        if not self.pending:
            return
        deleted_count = 0
        for m in self.pending:
            try:
                if HAS_SEND2TRASH:
                    send2trash(str(m.path))
                else:
                    trash = Path(m.path.parent) / ".ezdelete_trash"
                    trash.mkdir(exist_ok=True)
                    dest = trash / m.name
                    i = 1
                    while dest.exists():
                        dest = trash / f"{m.stem}_{i}{m.suffix}"
                        i += 1
                    m.path.rename(dest)
                deleted_count += 1
            except Exception:
                pass
        self.pending = []
        # Once committed, those actions can no longer be undone.
        self.history = []
        self.main_screen.btn_confirm.setEnabled(False)
        self.main_screen.btn_confirm.hide()
        sfx("confirm")
        self.refresh()
        QMessageBox.information(self, "Deleted",
                                f"{deleted_count} file(s) sent to the Recycle Bin.")

    # ── Refresh ──
    def refresh(self):
        if 0 <= self.idx < len(self.files):
            m = self.files[self.idx]
            self.main_screen.viewer.load(m)
            self.main_screen.progress.setMaximum(len(self.files))
            self.main_screen.progress.setValue(self.idx + 1)
            remaining = len(self.files) - self.idx - 1
            pending_count = len(self.pending)
            self.main_screen.stats.setText(
                f"{m.name}  —  {remaining} to go  —  {pending_count} waiting"
            )
        else:
            self.main_screen.viewer.pixmap = None
            self.main_screen.viewer.update()
            self.main_screen.progress.setValue(self.main_screen.progress.maximum())
            self.main_screen.stats.setText("Done. Nothing left to swipe.")
            if self.pending:
                QMessageBox.information(self, "Done",
                                        f"Finished! {len(self.pending)} file(s) waiting for confirmation.")


# ═════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═════════════════════════════════════════════════════════════════════════

def main():
    global SOUND
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    SOUND = SoundManager()
    load_fonts()

    # Palette tweaks
    from PyQt6.QtGui import QPalette
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(INK))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(GLASS_TEXT))
    palette.setColor(QPalette.ColorRole.Text, QColor(GLASS_TEXT))
    app.setPalette(palette)

    window = EZDelete()

    # Optional: folder path as first argument
    if len(sys.argv) > 1:
        folder = Path(sys.argv[1])
        if folder.is_dir():
            window.load_folder(folder)
            window.show_main()

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()