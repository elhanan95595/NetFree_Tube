import threading
import requests
import urllib3
import warnings
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore", category=urllib3.exceptions.InsecureRequestWarning)

class FlowLayout(QLayout):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self._hspacing = 15
        self._vspacing = 15

    def __del__(self):
        item = self.takeAt(0)
        while item: item = self.takeAt(0)

    def addItem(self, item): self._items.append(item)
    def count(self): return len(self._items)
    def itemAt(self, index): return self._items[index] if 0 <= index < len(self._items) else None
    def takeAt(self, index): return self._items.pop(index) if 0 <= index < len(self._items) else None
    def expandingDirections(self): return Qt.Orientation(0)
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.doLayout(QRect(0, 0, width, 0), True)
    def setGeometry(self, rect): super().setGeometry(rect); self.doLayout(rect, False)
    def sizeHint(self): return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items: size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def doLayout(self, rect, test_only):
        m = self.contentsMargins()
        effective_rect = rect.adjusted(+m.left(), +m.top(), -m.right(), -m.bottom())
        is_rtl = self.parentWidget().layoutDirection() == Qt.LayoutDirection.RightToLeft
        x = effective_rect.right() if is_rtl else effective_rect.x()
        y = effective_rect.y()
        line_height = 0

        for item in self._items:
            wid = item.widget()
            item_size = item.sizeHint()

            if is_rtl:
                if x - item_size.width() < effective_rect.left() and line_height > 0:
                    x = effective_rect.right(); y += line_height + self._vspacing; line_height = 0
                if not test_only: item.setGeometry(QRect(x - item_size.width(), y, item_size.width(), item_size.height()))
                x -= item_size.width() + self._hspacing
            else:
                if x + item_size.width() > effective_rect.right() and line_height > 0:
                    x = effective_rect.x(); y += line_height + self._vspacing; line_height = 0
                if not test_only: item.setGeometry(QRect(x, y, item_size.width(), item_size.height()))
                x += item_size.width() + self._hspacing

            line_height = max(line_height, item_size.height())
        return y + line_height - rect.y() + m.bottom()


class VideoCard(QFrame):
    def __init__(self, video, parent_ui, view_mode="grid"):
        super().__init__()
        self.video = video
        self.parent_ui = parent_ui
        self.view_mode = view_mode
        self.is_fav = self.parent_ui.db.is_favorite_video(self.video['id'])
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("card")
        self.setup_ui()

    def setup_ui(self):
        if self.view_mode == "list":
            self.setFixedHeight(140)
            layout = QHBoxLayout(self)
            t_size = (180, 100)
        else:
            self.setFixedSize(240, 310)
            layout = QVBoxLayout(self)
            t_size = (220, 124)

        self.setStyleSheet("""
            #card { background: #181818; border-radius: 12px; border: 1px solid #282828; }
            #card:hover { border-color: #cc0000; background: #202020; }
        """)

        img_container = QWidget()
        img_container.setFixedSize(*t_size)
        img_layout = QVBoxLayout(img_container)
        img_layout.setContentsMargins(0, 0, 5, 5)

        self.img_label = QLabel(img_container)
        self.img_label.setFixedSize(*t_size)
        self.img_label.setStyleSheet("background:#000; border-radius:8px;")

        duration = self.video.get('duration', '')
        if duration:
            dur_label = QLabel(duration)
            dur_label.setStyleSheet("background: rgba(0,0,0,0.8); color: white; font-size: 11px; padding: 2px 4px; border-radius: 4px;")
            img_layout.addStretch()
            h_lay = QHBoxLayout()
            if self.parent_ui.lang == "he": h_lay.addStretch()
            h_lay.addWidget(dur_label)
            if self.parent_ui.lang != "he": h_lay.addStretch()
            img_layout.addLayout(h_lay)

        info = QVBoxLayout()
        info.setSpacing(2)

        title = QLabel(self.video["title"])
        title.setWordWrap(True)
        title.setStyleSheet("color: white; font-weight: bold; font-size: 13px; background: transparent;")
        info.addWidget(title)

        raw_views = self.video.get('views', '0')
        try:
            v = int(raw_views)
            v_str = f"{v/1000:.1f}K" if v >= 1000 else str(v)
        except (ValueError, TypeError):
            v_str = str(raw_views)

        date_str = self.video.get('publishedAt', '')

        lbl_channel = QLabel(f"👤 {self.video.get('channel', 'Unknown')}")
        lbl_views = QLabel(f"👁️ צפיות: {v_str}")
        lbl_date = QLabel(f"📅 פורסם: {date_str}")

        for lbl in [lbl_channel, lbl_views, lbl_date]:
            lbl.setStyleSheet("color: #cccccc; font-size: 11px; background: transparent;")
            info.addWidget(lbl)

        actions_layout = QHBoxLayout()
        actions_layout.setContentsMargins(0,0,0,0)

        self.fav_btn = QPushButton("⭐" if self.is_fav else "☆")
        self.fav_btn.setFixedSize(30, 30)
        self.fav_btn.setStyleSheet(f"background: transparent; font-size: 16px; border: none; color: {'#FFD700' if self.is_fav else '#888'};")
        self.fav_btn.clicked.connect(self.toggle_favorite)

        actions_layout.addWidget(self.fav_btn)
        actions_layout.addStretch()

        info.addStretch()
        info.addLayout(actions_layout)

        if self.parent_ui.lang == "he" and self.view_mode == "list":
            layout.setDirection(QBoxLayout.Direction.RightToLeft)

        layout.addWidget(img_container)
        layout.addLayout(info)

        threading.Thread(target=self.load_thumb, daemon=True).start()

    def load_thumb(self):
        try:
            pix = QPixmap()
            pix.loadFromData(requests.get(self.video["thumb"], verify=False, timeout=5).content)
            self.img_label.setPixmap(pix.scaled(self.img_label.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
        except: pass

    def toggle_favorite(self):
        self.is_fav = self.parent_ui.db.toggle_favorite_video(
            self.video['id'], self.video['title'], self.video['thumb'], self.video.get('channel', '')
        )
        self.fav_btn.setText("⭐" if self.is_fav else "☆")
        self.fav_btn.setStyleSheet(f"background: transparent; font-size: 16px; border: none; color: {'#FFD700' if self.is_fav else '#888'};")

        # אינדקס 1 הוא כעת מועדפים!
        if self.parent_ui.pages_stack.currentIndex() == 1 and not self.is_fav:
            self.hide()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if not self.fav_btn.underMouse():
                self.parent_ui.play_video(self.video)