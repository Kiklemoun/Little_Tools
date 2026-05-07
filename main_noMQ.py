import sys
import os
import json
import math
import random
import calendar
import datetime
import webbrowser
import jieba
import sqlite3

# 【核心修改 1】踢除了 matplotlib，不再导入 plt，避免底层事件循环冲突！
from wordcloud import WordCloud
import networkx as nx
from networkx.algorithms import community
from pyvis.network import Network
from docx import Document

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QToolBar, QAction, QStackedWidget,
                             QLabel, QTextEdit, QLineEdit, QPushButton, QScrollArea,
                             QMessageBox, QFileDialog, QInputDialog, QComboBox,
                             QCheckBox, QGraphicsDropShadowEffect, QDialog, QFormLayout, QSpinBox)
from PyQt5.QtGui import QIcon, QFont, QColor, QMovie, QPainter, QPen, QPainterPath, QPixmap
from PyQt5.QtCore import Qt, QDate, QTimer, pyqtSignal, QPoint, QPropertyAnimation, QRect, QEasingCurve, QSize


# ==============================================================================
# ---- 魔法函数：获取资源绝对路径 ----
# ==============================================================================
def resource_path(relative_path):
    """获取程序运行时的绝对路径，适配 PyInstaller 打包环境"""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


GLOBAL_FONT_SIZE = 11

THEMES = {
    "星际暗夜 (Cosmos Dark)": {
        "bg_color": "#1e1e2e", "text_color": "#cdd6f4", "question_color": "#89b4fa",
        "answer_color": "#f5c2e7", "input_bg": "#313244", "border_color": "#45475a",
        "today_color": "#cba6f7", "select_color": "#89b4fa"
    },
    "极客亮白 (Geek Light)": {
        "bg_color": "#f8f9fa", "text_color": "#212529", "question_color": "#0d6efd",
        "answer_color": "#198754", "input_bg": "#ffffff", "border_color": "#dee2e6",
        "today_color": "#0dcaf0", "select_color": "#0d6efd"
    },
    "赛博霓虹 (Cyber Neon)": {
        "bg_color": "#0b0c10", "text_color": "#66fcf1", "question_color": "#ff007f",
        "answer_color": "#39ff14", "input_bg": "#1f2833", "border_color": "#45a29e",
        "today_color": "#ff007f", "select_color": "#39ff14"
    },
    "护眼暖阳 (Warm Sepia)": {
        "bg_color": "#f4ecd8", "text_color": "#5b4636", "question_color": "#8b4513",
        "answer_color": "#d2691e", "input_bg": "#fff8e7", "border_color": "#d3b89b",
        "today_color": "#e67e22", "select_color": "#d35400"
    }
}


class Particle:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.vx = random.uniform(-15, 15)
        self.vy = random.uniform(-20, -5)
        self.color = random.choice(
            [QColor("#FF3366"), QColor("#33FFCC"), QColor("#FFCC00"), QColor("#3399FF"), QColor("#CC33FF")])
        self.size = random.randint(6, 12)
        self.gravity = 0.8
        self.rotation = random.uniform(0, 360)
        self.rot_speed = random.uniform(-10, 10)


class ConfettiWidget(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.particles = [Particle(parent.width() / 2, parent.height() - 50) for _ in range(120)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_particles)
        self.timer.start(30)
        QTimer.singleShot(3000, self.deleteLater)

    def update_particles(self):
        for p in self.particles:
            p.x += p.vx
            p.y += p.vy
            p.vy += p.gravity
            p.rotation += p.rot_speed
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        for p in self.particles:
            painter.translate(p.x, p.y)
            painter.rotate(p.rotation)
            painter.fillRect(int(-p.size / 2), int(-p.size / 2), int(p.size), int(p.size), p.color)
            painter.rotate(-p.rotation)
            painter.translate(-p.x, -p.y)


# ==============================================================================
# ---- 【核心修改 2】纯原生 PyQt5 词云图片展示器 (彻底告别 matplotlib 闪退) ----
# ==============================================================================
class WordCloudViewer(QDialog):
    def __init__(self, img_path, title="思想星云图", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(850, 550)
        self.setStyleSheet(parent.styleSheet() if parent else "")

        layout = QVBoxLayout(self)
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.image_label)

        self.pixmap = QPixmap(img_path)
        self.update_image()

    def update_image(self):
        if not self.pixmap.isNull():
            # 动态根据窗口大小缩放图片
            self.image_label.setPixmap(
                self.pixmap.scaled(self.image_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_image()


class DateNode(QPushButton):
    def __init__(self, day, date_obj, parent=None):
        super().__init__(str(day), parent)
        self.date_obj = date_obj
        self.base_size = 44
        self.setFixedSize(self.base_size, self.base_size)
        self.setCursor(Qt.PointingHandCursor)
        self.is_today = (date_obj == QDate.currentDate())
        self.cx = 0
        self.cy = 0

        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(0)
        self.shadow.setOffset(0, 0)
        self.setGraphicsEffect(self.shadow)
        self.anim = QPropertyAnimation(self, b"geometry")
        self.apply_fixed_white_style()

    def set_center_pos(self, x, y):
        self.cx = x
        self.cy = y
        self.setGeometry(
            QRect(int(x - self.base_size / 2), int(y - self.base_size / 2), self.base_size, self.base_size))

    def apply_fixed_white_style(self):
        bg_color = "#0d6efd" if self.is_today else "#ffffff"
        color = "white" if self.is_today else "#333333"
        border = "2px solid #0d6efd" if self.is_today else "1px solid #cccccc"
        self.setFont(QFont("Arial", 11, QFont.Bold))
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg_color};
                color: {color}; border: {border};
                border-radius: {self.base_size // 2}px;
                padding: 0px; margin: 0px;
            }}
        """)

    def enterEvent(self, event):
        self.anim.stop()
        self.anim.setDuration(200)
        new_size = int(self.base_size * 1.3)
        self.anim.setEndValue(QRect(int(self.cx - new_size / 2), int(self.cy - new_size / 2), new_size, new_size))
        self.anim.setEasingCurve(QEasingCurve.OutBack)
        self.anim.start()
        self.shadow.setBlurRadius(20)
        self.shadow.setColor(QColor("#0d6efd"))
        self.setStyleSheet(
            self.styleSheet().replace(f"border-radius: {self.base_size // 2}px", f"border-radius: {new_size // 2}px"))

    def leaveEvent(self, event):
        self.anim.stop()
        self.anim.setDuration(200)
        self.anim.setEndValue(
            QRect(int(self.cx - self.base_size / 2), int(self.cy - self.base_size / 2), self.base_size, self.base_size))
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.start()
        self.shadow.setBlurRadius(0)
        self.setStyleSheet(self.styleSheet().replace(f"border-radius: {int(self.base_size * 1.3) // 2}px",
                                                     f"border-radius: {self.base_size // 2}px"))

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.anim.stop()
        self.anim.setDuration(100)
        expand_size = int(self.base_size * 1.5)
        self.anim.setEndValue(
            QRect(int(self.cx - expand_size / 2), int(self.cy - expand_size / 2), expand_size, expand_size))
        self.anim.start()


class SpiralCalendarWidget(QWidget):
    dateClicked = pyqtSignal(QDate)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.year = QDate.currentDate().year()
        self.month = QDate.currentDate().month()
        self.nodes = []
        self.node_centers = []

        self.center_gif = QLabel(self)
        self.center_gif.setFixedSize(140, 140)
        self.center_gif.setScaledContents(True)
        self.center_gif.setStyleSheet("background-color: transparent;")

        self.solar_system_path = resource_path(os.path.join("icon", "solar-system.gif"))
        if os.path.exists(self.solar_system_path):
            self.movie = QMovie(self.solar_system_path)
            self.center_gif.setMovie(self.movie)
            self.movie.start()
        else:
            self.center_gif.setText("🌌\n中心星系")
            self.center_gif.setStyleSheet("font-size: 20px; color: black; background: transparent;")
            self.center_gif.setAlignment(Qt.AlignCenter)

        self.setYearMonth(self.year, self.month)

    def setYearMonth(self, year, month):
        self.year = year
        self.month = month
        self.build_nodes()
        self.update_spiral_layout()

    def build_nodes(self):
        for btn in self.nodes: btn.deleteLater()
        self.nodes.clear()
        days_in_month = calendar.monthrange(self.year, self.month)[1]
        for day in range(1, days_in_month + 1):
            date_obj = QDate(self.year, self.month, day)
            btn = DateNode(day, date_obj, self)
            btn.clicked.connect(lambda checked, d=date_obj: self.dateClicked.emit(d))
            self.nodes.append(btn)
            btn.show()

    def update_spiral_layout(self):
        if not self.nodes: return
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        self.center_gif.move(int(cx - self.center_gif.width() / 2), int(cy - self.center_gif.height() / 2))
        self.node_centers.clear()

        start_radius = 90
        max_radius = min(w, h) / 2 - 40
        if max_radius < start_radius: max_radius = start_radius + 50

        total_angle = 2.4 * 2 * math.pi
        angle_step = total_angle / max(1, len(self.nodes) - 1)
        radius_step = (max_radius - start_radius) / max(1, len(self.nodes) - 1)

        for i, btn in enumerate(self.nodes):
            angle = i * angle_step
            r = start_radius + i * radius_step
            x = cx + r * math.cos(angle - math.pi / 2)
            y = cy + r * math.sin(angle - math.pi / 2)
            btn.set_center_pos(x, y)
            self.node_centers.append(QPoint(int(x), int(y)))
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_spiral_layout()

    def paintEvent(self, event):
        super().paintEvent(event)
        if len(self.node_centers) < 2: return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        line_color = QColor("#888888")
        line_color.setAlpha(120)
        painter.setPen(QPen(line_color, 2, Qt.DashLine))
        path = QPainterPath()
        path.moveTo(self.node_centers[0])
        for pt in self.node_centers[1:]: path.lineTo(pt)
        painter.drawPath(path)


class SettingsDialog(QDialog):
    def __init__(self, current_theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⚙️ 全局环境设置")
        self.setFixedSize(350, 200)
        layout = QFormLayout(self)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(THEMES.keys()))
        self.theme_combo.setCurrentText(current_theme)

        self.font_spinner = QSpinBox()
        self.font_spinner.setRange(9, 24)
        self.font_spinner.setValue(GLOBAL_FONT_SIZE)

        layout.addRow("🎨 界面主题方案:", self.theme_combo)
        layout.addRow("🔠 全局字体大小:", self.font_spinner)

        btn_box = QHBoxLayout()
        save_btn = QPushButton("保存应用")
        save_btn.clicked.connect(self.accept)
        btn_box.addStretch()
        btn_box.addWidget(save_btn)
        layout.addRow(btn_box)

    def get_settings(self):
        return self.theme_combo.currentText(), self.font_spinner.value()


class CyberRobot(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(90, 90)
        self.setScaledContents(True)
        self.setStyleSheet("background-color: transparent;")

        self.idle_gif_path = resource_path(os.path.join("icon", "robot_idle.gif"))
        if os.path.exists(self.idle_gif_path):
            self.movie = QMovie(self.idle_gif_path)
            self.setMovie(self.movie)
            self.movie.start()
        else:
            self.setText("🤖")
            self.setAlignment(Qt.AlignCenter)
            self.setStyleSheet("font-size: 50px; background-color: transparent;")

        self.setCursor(Qt.PointingHandCursor)
        self.bounce_offset = 0
        self.bounce_direction = 1
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate_bounce)
        self.timer.start(50)

    def animate_bounce(self):
        self.bounce_offset += 1 * self.bounce_direction
        if self.bounce_offset > 8:
            self.bounce_direction = -1
        elif self.bounce_offset < 0:
            self.bounce_direction = 1
        self.setContentsMargins(0, self.bounce_offset, 0, 8 - self.bounce_offset)

    def mousePressEvent(self, event):
        messages = ["滴滴... 检测到情绪波动！", "不要追求绝对掌控，允许不确定性发生！", "今日份赛博拥抱已送达！"]
        msg_box = QMessageBox(self.window())
        msg_box.setWindowTitle("赛博精灵")
        msg_box.setText(random.choice(messages))
        msg_box.setStyleSheet(self.window().styleSheet())
        msg_box.exec_()


STOP_WORDS = set(
    ["的", "了", "和", "是", "就", "都", "而", "及", "与", "着", "或", "一个", "没有", "我们", "你们", "他们", "自己",
     "可能", "好像", "还是", "但是", "所以", "今天", "明天", "然后", "其实", "就是", "呢", "啊", "哦", "吗", "在", "也",
     "对", "这", "那", "有", "我", "你", "他", "它", "让", "把", "被", "因为", "如果", "虽然", "去", "做", "能", "会",
     "要", "想", "觉得", "感觉", "些", "只", "到", "很", "非常", "从"])


class JournalApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("宇宙星轨复盘日志 (本地离线版)")
        self.resize(1100, 800)

        self.current_theme = "极客亮白 (Geek Light)"
        self.save_path = ""
        self.custom_qas = []
        self.tomorrow_tasks = []
        self.log_data_cache = {}
        self.current_editing_date = None

        self.init_sqlite_db()
        self.init_ui()
        self.apply_theme()
        self.init_calendar_date()

    def get_db_path(self):
        return os.path.join(os.getcwd(), 'daily_log_offline.db')

    def init_sqlite_db(self):
        try:
            conn = sqlite3.connect(self.get_db_path())
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS journal_entries (
                    log_date TEXT PRIMARY KEY,
                    q1_understanding TEXT,
                    q2_happiness TEXT,
                    q3_confusion_next_steps TEXT,
                    q4_tomorrow_plan TEXT,
                    custom_qa TEXT
                )
            ''')
            conn.commit()
            conn.close()
        except Exception as e:
            QMessageBox.critical(self, "本地数据库初始化失败", str(e))

    def get_db_connection(self):
        try:
            return sqlite3.connect(self.get_db_path())
        except Exception as e:
            QMessageBox.critical(self, "数据库错误", f"无法连接到本地数据库。\n{str(e)}")
            return None

    def init_ui(self):
        self.toolbar = QToolBar("Main Toolbar")
        self.toolbar.setMovable(False)
        self.toolbar.setIconSize(QSize(24, 24))
        self.addToolBar(self.toolbar)

        icon_dir = resource_path("icon")

        self.add_toolbar_action("设置路径", os.path.join(icon_dir, "Save_icon-icons.com_73702.png"), self.set_save_path)
        self.add_toolbar_action("新增问题", os.path.join(icon_dir, "add_icon-icons.com_74429.png"),
                                self.add_custom_entry)
        self.add_toolbar_action("删除问题", os.path.join(icon_dir,
                                                         "1486504830-delete-dustbin-empty-recycle-recycling-remove-trash_81361.png"),
                                self.delete_custom_entry)
        self.add_toolbar_action("导出Word", os.path.join(icon_dir, "8_icon-icons.com_73776.png"), self.export_word)
        self.add_toolbar_action("存入本地库", os.path.join(icon_dir, "Accept-database_36780.png"), self.save_to_db)
        self.add_toolbar_action("星系词网", os.path.join(icon_dir, "pie_chart_paper_notes_document_icon_131801.png"),
                                self.generate_stats)

        spacer = QWidget()
        spacer.setSizePolicy(spacer.sizePolicy().Expanding, spacer.sizePolicy().Preferred)
        self.toolbar.addWidget(spacer)

        settings_action = QAction(QIcon(os.path.join(icon_dir, "themes_icon-icons.com_72050.png")), "主题与设置", self)
        settings_action.triggered.connect(self.show_settings)
        self.toolbar.addAction(settings_action)

        self.stacked_widget = QStackedWidget()
        self.setCentralWidget(self.stacked_widget)

        self.calendar_page = QWidget()
        self.calendar_page.setObjectName("CalendarPage")
        self.calendar_layout = QVBoxLayout(self.calendar_page)

        self.nav_layout = QHBoxLayout()
        self.year_combo = QComboBox()
        self.month_combo = QComboBox()

        current_year = datetime.datetime.now().year
        for y in range(current_year - 10, current_year + 5): self.year_combo.addItem(f"{y}年", y)
        for m in range(1, 13): self.month_combo.addItem(f"{m}月", m)

        self.year_combo.currentIndexChanged.connect(self.update_calendar_page)
        self.month_combo.currentIndexChanged.connect(self.update_calendar_page)

        nav_title = QLabel("选择星历年月：")
        self.nav_layout.addWidget(nav_title)
        self.nav_layout.addWidget(self.year_combo)
        self.nav_layout.addWidget(self.month_combo)
        self.nav_layout.addStretch()

        self.calendar_widget = SpiralCalendarWidget()
        self.calendar_widget.dateClicked.connect(self.on_date_selected)

        self.calendar_layout.addLayout(self.nav_layout)
        self.calendar_layout.addWidget(self.calendar_widget, stretch=1)
        self.stacked_widget.addWidget(self.calendar_page)

        self.log_widget = QWidget()
        self.log_widget.setObjectName("LogPage")
        self.log_layout = QVBoxLayout(self.log_widget)

        self.header_layout = QHBoxLayout()
        self.log_date_label = QLabel("当前星历: 未知")
        self.log_date_label.setAlignment(Qt.AlignCenter)
        self.log_date_label.setProperty("class", "date_title")
        self.header_layout.addWidget(self.log_date_label, stretch=1)

        self.cyber_robot = CyberRobot()
        self.header_layout.addWidget(self.cyber_robot)
        self.log_layout.addLayout(self.header_layout)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)

        self.text_questions = [
            "1. 今天你理解了什么？",
            "2. 今天你开心的事情是什么？",
            "3. 今天你感到困惑或者忧虑的事情或问题是什么？你觉得下一步要怎么做？"
        ]
        self.default_text_edits = []

        for q in self.text_questions:
            q_label = QLabel(q)
            q_label.setProperty("class", "question_label")
            a_edit = QTextEdit()
            a_edit.setProperty("class", "answer_edit")
            a_edit.setMinimumHeight(120)
            self.default_text_edits.append(a_edit)
            self.scroll_layout.addWidget(q_label)
            self.scroll_layout.addWidget(a_edit)

        q4_label = QLabel("4. 明天最想做的事情？(回车添加新任务)")
        q4_label.setProperty("class", "question_label")
        self.scroll_layout.addWidget(q4_label)

        self.tasks_container = QWidget()
        self.tasks_layout = QVBoxLayout(self.tasks_container)
        self.tasks_layout.setContentsMargins(10, 0, 0, 0)
        self.scroll_layout.addWidget(self.tasks_container)

        self.new_task_input = QLineEdit()
        self.new_task_input.setPlaceholderText("在此输入计划，按回车键添加...")
        self.new_task_input.setProperty("class", "task_input")
        self.new_task_input.returnPressed.connect(self.add_tomorrow_task)
        self.scroll_layout.addWidget(self.new_task_input)

        self.scroll_area.setWidget(self.scroll_content)
        self.log_layout.addWidget(self.scroll_area)

        self.path_display_label = QLabel("📁 当前导出/保存路径：未设置")
        self.path_display_label.setProperty("class", "path_label")
        self.log_layout.addWidget(self.path_display_label)

        btn_back = QPushButton("保存并返回星系日历")
        btn_back.clicked.connect(self.switch_to_calendar)
        self.log_layout.addWidget(btn_back)

        self.stacked_widget.addWidget(self.log_widget)

    def show_settings(self):
        dialog = SettingsDialog(self.current_theme, self)
        dialog.setStyleSheet(self.styleSheet())
        if dialog.exec_() == QDialog.Accepted:
            theme_name, font_size = dialog.get_settings()
            global GLOBAL_FONT_SIZE
            GLOBAL_FONT_SIZE = font_size
            self.current_theme = theme_name
            font = QFont("Microsoft YaHei", GLOBAL_FONT_SIZE)
            QApplication.instance().setFont(font)
            self.apply_theme()

    def add_toolbar_action(self, name, icon_path, connect_func):
        action = QAction(QIcon(icon_path), name, self)
        action.triggered.connect(connect_func)
        self.toolbar.addAction(action)

    def apply_theme(self):
        theme = THEMES[self.current_theme]
        qss = f"""
        QMainWindow {{ background-color: {theme['bg_color']}; }}
        QWidget#CalendarPage, QWidget#CalendarPage QWidget {{ background-color: #ffffff; color: #333333; }}
        QWidget#CalendarPage QLabel {{ color: #333333; font-weight: bold; }}
        QWidget#CalendarPage QComboBox {{ background-color: #ffffff; color: #333333; border: 1px solid #cccccc; border-radius: 4px; padding: 4px; }}

        QWidget#LogPage, QWidget#LogPage QWidget {{ background-color: {theme['bg_color']}; color: {theme['text_color']}; }}
        QMessageBox, QDialog {{ background-color: {theme['bg_color']}; color: {theme['text_color']}; border: 2px solid {theme['border_color']}; }}
        QLabel.date_title {{ font-size: {GLOBAL_FONT_SIZE + 4}px; font-weight: bold; margin: 10px; color: {theme['question_color']}; }}
        QLabel.question_label {{ color: {theme['question_color']}; font-weight: bold; margin-top: 15px; }}
        QLabel.path_label {{ color: #888888; font-style: italic; margin-top: 5px; margin-bottom: 5px; }}

        QLineEdit, QTextEdit, QComboBox, QSpinBox {{ color: {theme['answer_color']}; background-color: {theme['input_bg']}; border: 1px solid {theme['border_color']}; border-radius: 6px; padding: 8px; }}
        QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{ border: 2px solid {theme['select_color']}; }}

        QLineEdit.custom_question {{ border: 1px dashed {theme['border_color']}; font-weight: bold; margin-top: 15px; }}
        QLineEdit.task_input {{ margin-top: 5px; }}

        QToolBar {{ background-color: {theme['bg_color']}; border: none; padding: 5px; }}
        QPushButton {{ background-color: {theme['input_bg']}; color: {theme['text_color']}; border: 1px solid {theme['border_color']}; padding: 8px 15px; border-radius: 6px; font-weight: bold; }}
        QPushButton:hover {{ background-color: {theme['select_color']}; color: {theme['bg_color']}; border: none; }}

        QCheckBox {{ color: {theme['answer_color']}; margin: 2px; }}
        QScrollBar:vertical {{ background: {theme['bg_color']}; width: 10px; margin: 0px 0px 0px 0px; }}
        QScrollBar::handle:vertical {{ background: {theme['border_color']}; min-height: 20px; border-radius: 5px; }}
        QScrollBar::handle:vertical:hover {{ background: {theme['select_color']}; }}
        """
        self.setStyleSheet(qss)

    def init_calendar_date(self):
        now = datetime.datetime.now()
        self.year_combo.setCurrentText(f"{now.year}年")
        self.month_combo.setCurrentText(f"{now.month}月")
        self.update_calendar_page()

    def update_calendar_page(self):
        self.calendar_widget.setYearMonth(self.year_combo.currentData(), self.month_combo.currentData())

    def add_tomorrow_task(self):
        text = self.new_task_input.text().strip()
        if text:
            self._build_task_checkbox(text, False)
            self.new_task_input.clear()

    def _build_task_checkbox(self, text, is_checked):
        cb = QCheckBox(text)
        cb.setChecked(is_checked)
        self.tasks_layout.addWidget(cb)
        self.tomorrow_tasks.append(cb)
        self.apply_theme()

    def clear_tasks(self):
        for cb in self.tomorrow_tasks:
            self.tasks_layout.removeWidget(cb)
            cb.deleteLater()
        self.tomorrow_tasks.clear()

    def on_date_selected(self, date):
        selected_date = date.toString("yyyy-MM-dd")
        if self.current_editing_date and self.stacked_widget.currentIndex() == 1:
            self.save_current_ui_to_cache()

        if selected_date not in self.log_data_cache:
            conn = self.get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT q1_understanding, q2_happiness, q3_confusion_next_steps, q4_tomorrow_plan, custom_qa FROM journal_entries WHERE log_date = ?",
                        (selected_date,))
                    result = cursor.fetchone()
                    if result:
                        reply_box = QMessageBox(self)
                        reply_box.setWindowTitle('检测到已有星历')
                        reply_box.setText(
                            f"本地数据库中已存在 {selected_date} 的记录。\n\n点击【Yes】清空重写；\n点击【No】载入编辑。")
                        reply_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
                        reply_box.setDefaultButton(QMessageBox.No)
                        reply_box.setStyleSheet(
                            "QMessageBox { background-color: #ffffff; } QLabel { color: #333333; font-size: 13px; font-weight: bold; } QPushButton { background-color: #f8f9fa; color: #333333; border: 1px solid #cccccc; padding: 6px 20px; border-radius: 4px; font-weight: bold; } QPushButton:hover { background-color: #0d6efd; color: white; border: none; }")
                        reply = reply_box.exec_()

                        if reply == QMessageBox.Yes:
                            cursor.execute("DELETE FROM journal_entries WHERE log_date = ?", (selected_date,))
                            conn.commit()
                            self.log_data_cache[selected_date] = {'default': ['', '', ''], 'tasks': [], 'custom': []}
                        else:
                            q1, q2, q3, q4_str, custom_json = result
                            tasks = []
                            if q4_str:
                                for line in q4_str.split('\n'):
                                    line = line.strip()
                                    if line.startswith('[√] '):
                                        tasks.append({'text': line[4:], 'checked': True})
                                    elif line.startswith('[ ] '):
                                        tasks.append({'text': line[4:], 'checked': False})
                            custom_parsed = []
                            if custom_json:
                                try:
                                    for k, v in json.loads(custom_json).items(): custom_parsed.append((k, v))
                                except:
                                    pass
                            self.log_data_cache[selected_date] = {'default': [q1 or "", q2 or "", q3 or ""],
                                                                  'tasks': tasks, 'custom': custom_parsed}
                    else:
                        self.log_data_cache[selected_date] = {'default': ['', '', ''], 'tasks': [], 'custom': []}
                except Exception as e:
                    QMessageBox.warning(self, "查询异常", str(e))
                finally:
                    conn.close()
            else:
                self.log_data_cache[selected_date] = {'default': ['', '', ''], 'tasks': [], 'custom': []}

        self.current_editing_date = selected_date
        self.load_ui_from_cache(selected_date)
        self.log_date_label.setText(f"当前星历日志: {selected_date}")
        self.stacked_widget.setCurrentIndex(1)

    def load_ui_from_cache(self, target_date):
        for edit in self.default_text_edits: edit.clear()
        self.clear_tasks()
        for container, _, _ in self.custom_qas:
            self.scroll_layout.removeWidget(container)
            container.deleteLater()
        self.custom_qas.clear()

        data = self.log_data_cache.get(target_date, {})
        for i, text in enumerate(data.get('default', [])):
            if i < len(self.default_text_edits): self.default_text_edits[i].setPlainText(text)
        for task in data.get('tasks', []): self._build_task_checkbox(task['text'], task['checked'])
        for q_text, a_text in data.get('custom', []): self._build_custom_entry_widget(q_text, a_text)

    def save_current_ui_to_cache(self):
        if not self.current_editing_date: return
        self.log_data_cache[self.current_editing_date] = {
            'default': [edit.toPlainText() for edit in self.default_text_edits],
            'tasks': [{"text": cb.text(), "checked": cb.isChecked()} for cb in self.tomorrow_tasks],
            'custom': [(q.text(), a.toPlainText()) for _, q, a in self.custom_qas]
        }

    def switch_to_calendar(self):
        self.save_current_ui_to_cache()
        self.stacked_widget.setCurrentIndex(0)

    def show_confetti(self):
        self.confetti = ConfettiWidget(self)
        self.confetti.resize(self.size())
        self.confetti.show()

    def save_to_db(self):
        if self.stacked_widget.currentIndex() == 0:
            QMessageBox.warning(self, "提示", "请先进入日志界面进行编写！")
            return

        current_date = self.current_editing_date
        if not current_date: return

        q1 = self.default_text_edits[0].toPlainText().strip()
        q2 = self.default_text_edits[1].toPlainText().strip()
        q3 = self.default_text_edits[2].toPlainText().strip()
        q4_formatted = "\n".join([f"[{'√' if cb.isChecked() else ' '}] {cb.text()}" for cb in self.tomorrow_tasks])
        custom_dict = {q.text().strip(): a.toPlainText().strip() for _, q, a in self.custom_qas if q.text().strip()}
        custom_json_str = json.dumps(custom_dict, ensure_ascii=False)

        conn = self.get_db_connection()
        if conn:
            try:
                cursor = conn.cursor()
                sql = """
                INSERT INTO journal_entries 
                (log_date, q1_understanding, q2_happiness, q3_confusion_next_steps, q4_tomorrow_plan, custom_qa) 
                VALUES (?, ?, ?, ?, ?, ?) 
                ON CONFLICT(log_date) DO UPDATE SET 
                q1_understanding=excluded.q1_understanding, 
                q2_happiness=excluded.q2_happiness,
                q3_confusion_next_steps=excluded.q3_confusion_next_steps, 
                q4_tomorrow_plan=excluded.q4_tomorrow_plan,
                custom_qa=excluded.custom_qa
                """
                cursor.execute(sql, (current_date, q1, q2, q3, q4_formatted, custom_json_str))
                conn.commit()
                conn.close()

                self.save_current_ui_to_cache()
                msg = QMessageBox(self)
                msg.setWindowTitle("星系同步完成")
                msg.setText(f"【{current_date}】的思想数据已成功锚定至本地数据库！")
                msg.setStyleSheet(self.styleSheet())
                msg.exec_()

                self.show_confetti()

            except Exception as e:
                QMessageBox.critical(self, "写入失败", f"存储时发生错误：\n{str(e)}")
                if conn: conn.close()

    def export_word(self):
        if not self.save_path:
            QMessageBox.warning(self, "警告", "请先设置保存路径！")
            return
        if self.stacked_widget.currentIndex() == 0:
            QMessageBox.warning(self, "提示", "请先进入日志界面！")
            return

        self.save_current_ui_to_cache()
        current_date = self.current_editing_date
        data = self.log_data_cache.get(current_date, {'default': [], 'tasks': [], 'custom': []})

        doc = Document()
        doc.add_heading(f"个人日志复盘 - {current_date}", 0)
        for i, q_text in enumerate(self.text_questions):
            doc.add_heading(q_text, level=2)
            ans = data['default'][i] if i < len(data.get('default', [])) else ""
            doc.add_paragraph(ans if ans else "(未填写)")

        doc.add_heading("4. 明日计划任务", level=2)
        tasks = data.get('tasks', [])
        if not tasks:
            doc.add_paragraph("(未填写)")
        else:
            for task in tasks: doc.add_paragraph(f"[{'√' if task['checked'] else ' '}] {task['text']}")

        custom_data = data.get('custom', [])
        if custom_data:
            doc.add_heading("自定义扩展问题", level=1)
            for q_text, a_text in custom_data:
                if q_text.strip():
                    doc.add_heading(q_text, level=2)
                    doc.add_paragraph(a_text if a_text else "(未填写)")

        try:
            file_name = f"Daily_Log_{current_date}.docx"
            full_path = os.path.join(self.save_path, file_name)
            doc.save(full_path)
            QMessageBox.information(self, "导出成功", f"日志已导出至：\n{full_path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))

    def add_custom_entry(self):
        if self.stacked_widget.currentIndex() == 0: return
        self._build_custom_entry_widget("", "")
        self.scroll_area.verticalScrollBar().setValue(self.scroll_area.verticalScrollBar().maximum())

    def _build_custom_entry_widget(self, q_text_val, a_text_val):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        q_edit = QLineEdit()
        q_edit.setPlaceholderText("请输入自定义问题...")
        q_edit.setProperty("class", "custom_question")
        q_edit.setText(q_text_val)
        a_edit = QTextEdit()
        a_edit.setProperty("class", "answer_edit")
        a_edit.setMinimumHeight(120)
        a_edit.setPlainText(a_text_val)
        layout.addWidget(q_edit)
        layout.addWidget(a_edit)
        self.scroll_layout.addWidget(container)
        self.custom_qas.append((container, q_edit, a_edit))
        self.apply_theme()

    def delete_custom_entry(self):
        if self.stacked_widget.currentIndex() == 0 or not self.custom_qas: return
        options = [q_edit.text().strip() or f"[未填写] 新增条目 {i + 1}" for i, (_, q_edit, _) in
                   enumerate(self.custom_qas)]
        item, ok = QInputDialog.getItem(self, "删除", "选择要删除的条目：", options, 0, False)
        if ok and item:
            index = options.index(item)
            container, _, _ = self.custom_qas.pop(index)
            self.scroll_layout.removeWidget(container)
            container.deleteLater()

    def set_save_path(self):
        directory = QFileDialog.getExistingDirectory(self, "选择保存路径", "./")
        if directory:
            self.save_path = directory
            self.path_display_label.setText(f"📁 当前导出/保存路径：{self.save_path}")

    # ================= 【核心修改 3】无懈可击的安全生成引擎 =================
    def generate_stats(self):
        if self.stacked_widget.currentIndex() == 0: return
        self.save_current_ui_to_cache()
        data = self.log_data_cache.get(self.current_editing_date, {})
        all_text = " ".join(data.get('default', [])) + " " + " ".join(
            [t['text'] for t in data.get('tasks', [])]) + " " + " ".join([a for _, a in data.get('custom', [])])

        words = [w for w in jieba.cut(all_text) if w not in STOP_WORDS and len(w) > 1]
        if not words: words = [w for w in jieba.cut(all_text) if len(w.strip()) > 0]
        if len(words) < 2:
            QMessageBox.warning(self, "提示", "内容过少，无法进行星系图计算！请至少写下几个词吧~")
            return

        try:
            # 1. 后台生成词云图并保存，摒弃 matplotlib 的 plt.show()
            font_path = "msyh.ttc" if sys.platform == "win32" else None
            wc = WordCloud(font_path=font_path, width=800, height=500,
                           background_color=THEMES[self.current_theme]['bg_color'], colormap="cool").generate(
                " ".join(words))

            save_dir = self.save_path if self.save_path else os.getcwd()
            wc_img_path = os.path.join(save_dir, f"WordCloud_{self.current_editing_date}.png")
            wc.to_file(wc_img_path)  # 原生方式直接保存图片

            # 2. 交互词网逻辑
            co_occur = __import__("collections").defaultdict(int)
            window_size = min(3, len(words))
            for i in range(len(words) - window_size + 1):
                for w1 in words[i:i + window_size]:
                    for w2 in words[i:i + window_size]:
                        if w1 != w2:
                            co_occur[tuple(sorted([w1, w2]))] += 1

            G = nx.Graph()
            for (w1, w2), weight in co_occur.items():
                if weight >= 1: G.add_edge(w1, w2, weight=weight)

            if len(G.nodes) > 0:
                communities = community.greedy_modularity_communities(G)
                colors = ["#FF5733", "#33FF57", "#3357FF", "#F333FF", "#33FFF3", "#F3FF33", "#FF8C00"]
                bg_col = THEMES[self.current_theme]['bg_color']
                font_col = THEMES[self.current_theme]['text_color']

                net = Network(height="700px", width="100%", bgcolor=bg_col, font_color=font_col)
                for i, comm in enumerate(communities):
                    for node in comm:
                        net.add_node(node, label=node, size=15 + G.degree(node) * 5, color=colors[i % len(colors)])
                for edge in G.edges(data=True):
                    net.add_edge(edge[0], edge[1], value=edge[2]['weight'])

                net.set_options(
                    '{"physics": {"forceAtlas2Based": {"gravitationalConstant": -50, "springLength": 100}, "minVelocity": 0.75, "solver": "forceAtlas2Based"}}')
                html_path = os.path.join(save_dir, f"Network_{self.current_editing_date}.html")
                net.save_graph(html_path)

                QMessageBox.information(self, "生成成功",
                                        "思想星云生成完毕！\n\n动态星网将在浏览器中展开，\n词云图片即将弹出。")
                webbrowser.open('file://' + os.path.realpath(html_path))
            else:
                QMessageBox.information(self, "提示", "词汇太少无法形成连线，但已为您生成星云图！")

            # 使用原生的 PyQt 弹窗展示刚才生成的词云图，安全且美观！
            self.wc_viewer = WordCloudViewer(wc_img_path, f"{self.current_editing_date} - 思想星云图", self)
            self.wc_viewer.exec_()

        except FileNotFoundError as e:
            if 'template.html' in str(e):
                QMessageBox.critical(self, "环境缺失",
                                     "无法生成星网：缺少 PyVis 底层模板！\n解决办法：请使用最新的 build_app.py 重新打包，它包含了 --collect-data 指令。")
            else:
                QMessageBox.critical(self, "生成失败", str(e))
        except Exception as e:
            QMessageBox.critical(self, "生成错误", f"发生意外错误：\n{str(e)}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei", GLOBAL_FONT_SIZE))
    window = JournalApp()
    window.show()
    sys.exit(app.exec_())