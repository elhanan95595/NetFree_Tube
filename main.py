import sys
import os
import traceback
import webbrowser
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings

from strings import STRINGS
from db_manager import DBManager
from ui_widgets import FlowLayout, VideoCard
from api_workers import SearchWorker

def custom_excepthook(exc_type, exc_value, exc_traceback):
    print("\\n=== שגיאת מערכת חמורה נתפסה! ===")
    print(f"Type: {exc_type.__name__}")
    print(f"Message: {exc_value}")
    traceback.print_tb(exc_traceback)
    print("================================\\n")

sys.excepthook = custom_excepthook


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = DBManager()
        self.settings = QSettings("NetFreeTube", "App")
        self.load_settings()
        self.all_videos = []

        self.profile = QWebEngineProfile("NetFreeProfile", self)
        self.profile.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)

        self.init_ui()

    def load_settings(self):
        self.lang = self.settings.value("lang", "he")
        self.view_mode = self.settings.value("view_mode", "grid")
        self.last_limit = int(self.settings.value("limit", 20))
        self.last_mode = int(self.settings.value("play_mode", 0))
        self.save_hist = self.settings.value("save_hist", True, type=bool)

    def save_settings(self):
        self.settings.setValue("lang", self.lang)
        self.settings.setValue("view_mode", self.view_mode)
        self.settings.setValue("limit", self.limit.value())
        self.settings.setValue("play_mode", self.mode_combo.currentIndex())

        if hasattr(self, 'history_cb'):
            self.save_hist = self.history_cb.isChecked()
            self.settings.setValue("save_hist", self.save_hist)

    def init_ui(self):
        t = STRINGS[self.lang]
        self.setWindowTitle(t["title"])
        self.resize(1300, 900)

        self.setStyleSheet("""
            QMainWindow { background: #0a0a0a; color: white; }
            QLabel { color: white; }
            QComboBox, QLineEdit, QSpinBox { color: white; background: #1a1a1a; border: 1px solid #444; border-radius: 5px; padding: 5px; }
            QComboBox QAbstractItemView { color: white; background: #282828; selection-background-color: #cc0000; }
        """)

        direction = Qt.LayoutDirection.RightToLeft if self.lang == "he" else Qt.LayoutDirection.LeftToRight
        self.setLayoutDirection(direction)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.main_layout = QHBoxLayout(central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(220)
        self.sidebar.setStyleSheet("""
            QFrame { background-color: #121212; border-right: 1px solid #282828; border-left: 1px solid #282828; }
            QPushButton { text-align: left; padding: 15px; background: transparent; border: none; font-size: 15px; color: #e0e0e0; }
            QPushButton[lang="he"] { text-align: right; }
            QPushButton:hover { background-color: #282828; border-radius: 8px; }
            QPushButton:checked { background-color: #cc0000; color: white; font-weight: bold; border-radius: 8px; }
        """)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(10, 20, 10, 20)

        logo = QLabel("NetFree Tube")
        logo.setStyleSheet("font-size: 20px; font-weight: bold; color: white; padding-bottom: 20px; border: none;")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sidebar_layout.addWidget(logo)

        self.nav_buttons = QButtonGroup(self)
        self.nav_buttons.setExclusive(True)

        nav_items = [
            (t["search"], 0),
            (t["favorite"], 1),
            (t["history"], 2),
            (t["settings"], 3)
        ]

        for text, index in nav_items:
            btn = QPushButton(text)
            btn.setProperty("lang", self.lang)
            btn.setCheckable(True)
            if index == 0: btn.setChecked(True)
            btn.clicked.connect(lambda checked, idx=index: self.switch_page(idx))
            self.nav_buttons.addButton(btn, index)
            sidebar_layout.addWidget(btn)

        sidebar_layout.addStretch()

        self.support_btn = QPushButton(t["support_me"])
        self.support_btn.setStyleSheet("background: #ff5e5b; color: white; border-radius: 8px; font-weight: bold; margin-bottom: 10px; text-align: right;")
        self.support_btn.clicked.connect(lambda: webbrowser.open("https://ko-fi.com/faisel"))
        sidebar_layout.addWidget(self.support_btn)

        self.lang_btn = QPushButton("English 🌐" if self.lang == "he" else "🌐 עברית")
        self.lang_btn.setProperty("lang", self.lang)
        self.lang_btn.clicked.connect(self.toggle_lang)
        sidebar_layout.addWidget(self.lang_btn)

        footer = QLabel(t["version"])
        footer.setStyleSheet("color: #666; font-size: 11px; margin-top: 10px; border: none;")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sidebar_layout.addWidget(footer)

        content_container = QWidget()
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(20, 20, 20, 20)

        self.pages_stack = QStackedWidget()
        self.search_page = self.create_search_page(t)
        self.favorites_page = self.create_grid_page("favorites")
        self.history_page = self.create_grid_page("history")
        self.settings_page = self.create_settings_page(t)
        self.player_page = self.create_player_page(t)

        self.pages_stack.addWidget(self.search_page)     # 0
        self.pages_stack.addWidget(self.favorites_page)  # 1
        self.pages_stack.addWidget(self.history_page)    # 2
        self.pages_stack.addWidget(self.settings_page)   # 3
        self.pages_stack.addWidget(self.player_page)     # 4

        content_layout.addWidget(self.pages_stack)

        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setHidden(True)
        self.console.setFixedHeight(120)
        self.console.setStyleSheet("background:#000; color:#0f0; font-family:Consolas; border-radius: 8px;")
        content_layout.addWidget(self.console)

        self.main_layout.addWidget(self.sidebar)
        self.main_layout.addWidget(content_container, 1)

    def create_settings_page(self, t):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(t["settings"])
        title.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 20px; border: none;")
        layout.addWidget(title)

        content = QFrame()
        content.setStyleSheet("QFrame { background: #121212; border-radius: 12px; border: 1px solid #282828; padding: 20px; }")
        c_layout = QVBoxLayout(content)
        c_layout.setSpacing(20)

        self.history_cb = QCheckBox(t["save_history"])
        self.history_cb.setChecked(self.save_hist)
        self.history_cb.setStyleSheet("font-size: 14px; border: none; background: transparent;")
        self.history_cb.stateChanged.connect(self.save_settings)
        c_layout.addWidget(self.history_cb)

        layout.addWidget(content)
        layout.addStretch()
        return page

    def create_search_page(self, t):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QHBoxLayout()
        self.view_btn = QPushButton("📋" if self.view_mode == "grid" else "⣿")
        self.view_btn.setFixedSize(35, 35)
        self.view_btn.setStyleSheet("background: #282828; color: white; border-radius: 5px; border: none;")
        self.view_btn.clicked.connect(self.toggle_view)

        self.mode_combo = QComboBox()
        self.mode_combo.addItems([t["mode_internal"], t["mode_this_window"], t["mode_mini"], t["mode_external"]])
        self.mode_combo.setCurrentIndex(self.last_mode)
        self.mode_combo.setFixedHeight(35)
        self.mode_combo.currentIndexChanged.connect(self.save_settings)

        self.q_input = QLineEdit()
        self.q_input.setPlaceholderText(t["search_placeholder"])
        self.q_input.setFixedHeight(35)
        self.q_input.returnPressed.connect(self.start_search)

        self.limit = QSpinBox()
        self.limit.setRange(1, 100)
        self.limit.setValue(self.last_limit)
        self.limit.setFixedHeight(35)
        self.limit.valueChanged.connect(self.save_settings)

        self.s_btn = QPushButton(t["search_btn"])
        self.s_btn.setFixedHeight(35)
        self.s_btn.clicked.connect(self.start_search)
        self.s_btn.setStyleSheet("background: #cc0000; color: white; font-weight: bold; border-radius: 5px; padding: 0 20px; border: none;")

        self.log_btn = QPushButton("🐞")
        self.log_btn.setFixedSize(35, 35)
        self.log_btn.setStyleSheet("background: #282828; color: white; border-radius: 5px; border: none;")
        self.log_btn.clicked.connect(self.toggle_log)

        header.addWidget(self.view_btn)
        header.addWidget(self.mode_combo)
        header.addWidget(self.q_input, 1)
        header.addWidget(self.limit)
        header.addWidget(self.s_btn)
        header.addWidget(self.log_btn)

        self.res_container = QWidget()
        self.search_scroll = QScrollArea()
        self.search_scroll.setWidgetResizable(True)
        self.search_scroll.setStyleSheet("border:none; background:transparent;")
        self.search_scroll.setWidget(self.res_container)

        layout.addLayout(header)
        layout.addSpacing(15)
        layout.addWidget(self.search_scroll)
        return page

    def create_grid_page(self, page_type):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QHBoxLayout()
        title = QLabel("⭐ סרטונים מועדפים" if page_type == "favorites" else "🕒 היסטוריית צפייה")
        title.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 10px; border: none;")
        header.addWidget(title)

        if page_type == "history":
            clear_btn = QPushButton("🗑️ נקה היסטוריה")
            clear_btn.setStyleSheet("background: #cc0000; color: white; border-radius: 5px; padding: 5px 15px; border: none;")
            clear_btn.clicked.connect(self.clear_history)
            header.addStretch()
            header.addWidget(clear_btn)

        container = QWidget()
        setattr(self, f"{page_type}_container", container)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border:none; background:transparent;")
        scroll.setWidget(container)
        setattr(self, f"{page_type}_scroll", scroll)

        layout.addLayout(header)
        layout.addWidget(scroll)
        return page

    def create_player_page(self, t):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)

        self.wv = QWebEngineView()
        self.wv.setPage(QWebEnginePage(self.profile, self.wv))
        self.wv.setStyleSheet("background: black;")

        btn_back = QPushButton(t.get("back_to_results", "חזרה"))
        btn_back.setFixedHeight(35)
        btn_back.setStyleSheet("background: #282828; color: white; border-radius: 5px; font-weight: bold; border: none;")
        btn_back.clicked.connect(lambda: self.switch_page(0))

        layout.addWidget(btn_back)
        layout.addWidget(self.wv, 1)
        return page

    def switch_page(self, index):
        try:
            self.pages_stack.setCurrentIndex(index)
            btn = self.nav_buttons.button(index)
            if btn: btn.setChecked(True)

            if index == 1: self.load_favorites()
            elif index == 2: self.load_history()
        except Exception as e:
            self.console.setHidden(False)
            self.console.appendPlainText(f"❌ שגיאה במעבר עמוד: {str(e)}")

    def load_favorites(self):
        try:
            self.console.appendPlainText("שולף מועדפים ממסד הנתונים...")
            records = self.db.get_favorite_videos()
            self.populate_grid("favorites", records)
        except Exception as e:
            self.console.setHidden(False)
            self.console.appendPlainText(f"❌ קריסה נמנעה בטעינת מועדפים: {str(e)}")

    def load_history(self):
        try:
            self.console.appendPlainText("שולף היסטוריה ממסד הנתונים...")
            records = self.db.get_history()
            self.populate_grid("history", records)
        except Exception as e:
            self.console.setHidden(False)
            self.console.appendPlainText(f"❌ קריסה נמנעה בטעינת היסטוריה: {str(e)}")

    def clear_history(self):
        self.db.clear_history()
        self.load_history()

    def populate_grid(self, page_type, records):
        try:
            scroll_area = getattr(self, f"{page_type}_scroll")
            old_container = getattr(self, f"{page_type}_container")
            old_container.deleteLater()

            new_container = QWidget()
            setattr(self, f"{page_type}_container", new_container)
            scroll_area.setWidget(new_container)

            new_layout = FlowLayout(new_container)
            for row in records:
                vid_id = row[0] if len(row) > 0 else ""
                title = row[1] if len(row) > 1 else "Unknown"
                thumb = row[2] if len(row) > 2 else ""
                channel = row[3] if len(row) > 3 else "Unknown"

                vid_dict = {"id": vid_id, "title": title, "thumb": thumb, "channel": channel, "views": "?", "duration": "", "publishedAt": ""}
                new_layout.addWidget(VideoCard(vid_dict, self, "grid"))

            new_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        except Exception as e:
            self.console.setHidden(False)
            self.console.appendPlainText(f"❌ שגיאה בבניית תצוגת הכרטיסיות: {str(e)}")

    def toggle_lang(self):
        self.lang = "en" if self.lang == "he" else "he"
        self.save_settings()
        old_central = self.centralWidget()
        self.init_ui()
        old_central.deleteLater()
        self.render_all_videos_safely()

    def toggle_view(self):
        self.view_mode = "list" if self.view_mode == "grid" else "grid"
        self.view_btn.setText("📋" if self.view_mode == "grid" else "⣿")
        self.save_settings()
        self.render_all_videos_safely()

    def toggle_log(self):
        self.console.setHidden(not self.console.isHidden())

    def start_search(self):
        q = self.q_input.text().strip()
        if not q: return
        self.all_videos = []
        self.console.clear()
        self.s_btn.setEnabled(False)

        if self.res_container.layout():
            layout = self.res_container.layout()
            while layout.count():
                item = layout.takeAt(0)
                if item.widget(): item.widget().deleteLater()
        else:
            layout = FlowLayout(self.res_container) if self.view_mode == "grid" else QVBoxLayout(self.res_container)
            self.res_container.setLayout(layout)

        self.res_container.layout().setAlignment(Qt.AlignmentFlag.AlignTop)

        self.worker = SearchWorker(q, self.limit.value())
        self.worker.video_found.connect(self.append_single_video)
        self.worker.log_msg.connect(self.console.appendPlainText)
        self.worker.finished_search.connect(lambda: self.s_btn.setEnabled(True))
        self.worker.start()

    def append_single_video(self, v):
        self.all_videos.append(v)
        card = VideoCard(v, self, self.view_mode)
        self.res_container.layout().addWidget(card)

    def render_all_videos_safely(self):
        if self.res_container.layout():
            layout = self.res_container.layout()
            while layout.count():
                item = layout.takeAt(0)
                if item.widget(): item.widget().deleteLater()
        else:
            layout = FlowLayout(self.res_container) if self.view_mode == "grid" else QVBoxLayout(self.res_container)
            self.res_container.setLayout(layout)

        layout = self.res_container.layout()
        for v in self.all_videos:
            layout.addWidget(VideoCard(v, self, self.view_mode))
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

    def play_video(self, video):
        if self.save_hist:
            self.db.add_to_history(video["id"], video["title"], video["thumb"], video.get("channel", ""))

        mode = self.mode_combo.currentIndex()
        origin = "https://netfree.tube"
        html = f'<html><body style="margin:0;background:#000;"><iframe width="100%" height="100%" src="https://www.youtube.com/embed/{video["id"]}?autoplay=1&origin={origin}" frameborder="0" allowfullscreen></iframe></body></html>'

        if mode == 1:
            self.wv.setHtml(html, QUrl(origin))
            self.switch_page(4) # נגן ממוקם כעת באינדקס 4
        elif mode == 3:
            webbrowser.open(f"https://www.youtube.com/watch?v={video['id']}")
        else:
            self.sep = QDialog(self)
            self.sep.resize(900, 550)
            lay = QVBoxLayout(self.sep)
            lay.setContentsMargins(0,0,0,0)
            wv = QWebEngineView()
            wv.setHtml(html, QUrl(origin))
            lay.addWidget(wv)
            self.sep.show()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())