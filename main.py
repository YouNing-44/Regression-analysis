import os
import sys
import numpy as np
import pandas as pd

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QGridLayout, QLabel, QTextEdit, QLineEdit, QPushButton, QComboBox, 
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, 
    QMessageBox, QFrame, QSplitter, QGroupBox, QDoubleSpinBox, QDialog, QCheckBox,
    QScrollArea, QListWidget, QListWidgetItem, QInputDialog
)
from PySide6.QtCore import Qt, QSize, QThread, Signal
from PySide6.QtGui import QIcon, QFont, QPalette, QColor, QPixmap, QKeySequence

# Matplotlib integration
import matplotlib
matplotlib.use('QtAgg')
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# Import our regression calculation backend
import regression


import csv
import io

class PasteTableWidget(QTableWidget):
    def __init__(self, rows=50, columns=2, parent=None):
        super().__init__(rows, columns, parent)
        self.setHorizontalHeaderLabels(["X (自变量)", "Y (因变量)"])
        
    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Paste):
            self.handle_paste()
        elif event.matches(QKeySequence.Delete):
            self.handle_delete()
        else:
            super().keyPressEvent(event)
            
    def handle_delete(self):
        for item in self.selectedItems():
            item.setText("")
            
    def handle_paste(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text()
        if not text:
            return
            
        rows = text.strip().split('\n')
        if not rows:
            return
            
        current_row = self.currentRow()
        current_col = self.currentColumn()
        
        if current_row == -1:
            current_row = 0
        if current_col == -1:
            current_col = 0
            
        reader = csv.reader(rows, delimiter='\t')
        for r_idx, row in enumerate(reader):
            if current_row + r_idx >= self.rowCount():
                self.insertRow(self.rowCount())
            for c_idx, val in enumerate(row):
                if current_col + c_idx >= self.columnCount():
                    self.insertColumn(self.columnCount())
                
                item = QTableWidgetItem(val.strip())
                item.setTextAlignment(Qt.AlignCenter)
                self.setItem(current_row + r_idx, current_col + c_idx, item)

class OCRWorker(QThread):
    finished = Signal(str)
    error = Signal(str)
    
    def __init__(self, image_path, engine_type='auto'):
        super().__init__()
        self.image_path = image_path
        self.engine_type = engine_type
        
    def run(self):
        try:
            import regression
            text = regression.parse_image_to_tsv(self.image_path, self.engine_type)
            self.finished.emit(text)
        except Exception as e:
            self.error.emit(str(e))



class MetricCard(QFrame):
    """Custom styled card widget to display high-level stats."""
    def __init__(self, title, value, description, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setFrameShadow(QFrame.Raised)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)
        
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("color: #a1a1aa; font-size: 12px; font-weight: 500;")
        
        self.val_lbl = QLabel(value)
        self.val_lbl.setStyleSheet("color: #ffffff; font-size: 20px; font-weight: bold;")
        self.val_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        
        self.desc_lbl = QLabel(description)
        self.desc_lbl.setStyleSheet("color: #06b6d4; font-size: 11px;")
        self.desc_lbl.setWordWrap(True)
        
        layout.addWidget(self.title_lbl)
        layout.addWidget(self.val_lbl)
        layout.addWidget(self.desc_lbl)
        
        self.setStyleSheet("""
            MetricCard {
                background-color: #202024;
                border: 1px solid #2d2d34;
                border-radius: 8px;
            }
            MetricCard:hover {
                border-color: #8b5cf6;
                background-color: #242429;
            }
        """)

    def update_values(self, value, description, desc_color="#06b6d4"):
        self.val_lbl.setText(value)
        self.desc_lbl.setText(description)
        self.desc_lbl.setStyleSheet(f"color: {desc_color}; font-size: 11px;")


class MapplotCanvas(FigureCanvas):
    """Custom Matplotlib canvas matching the app's dark theme."""
    def __init__(self, width=5, height=4, dpi=100):
        # Configure matplotlib style sheet parameters for dark theme
        matplotlib.rcParams['text.color'] = '#f4f4f5'
        matplotlib.rcParams['axes.labelcolor'] = '#a1a1aa'
        matplotlib.rcParams['xtick.color'] = '#71717a'
        matplotlib.rcParams['ytick.color'] = '#71717a'
        matplotlib.rcParams['grid.color'] = '#2d2d34'
        matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
        matplotlib.rcParams['axes.unicode_minus'] = False
        
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor='#202024')
        self.axes = self.fig.add_subplot(111, facecolor='#18181b')
        self.axes.spines['bottom'].set_color('#3f3f46')
        self.axes.spines['top'].set_color('#2d2d34')
        self.axes.spines['left'].set_color('#3f3f46')
        self.axes.spines['right'].set_color('#2d2d34')
        
        super().__init__(self.fig)
        self.fig.tight_layout()


class PlotExportDialog(QDialog):
    """Dialog for customizing advanced plot export settings."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("高级图表导出设置")
        self.setMinimumWidth(380)
        self.setStyleSheet("""
            QDialog {
                background-color: #202024;
                border: 1px solid #2d2d34;
            }
            QCheckBox {
                color: #e4e4e7;
                font-size: 12px;
                spacing: 5px;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
            QLabel {
                color: #e4e4e7;
                font-size: 12px;
            }
            QComboBox {
                background-color: #18181b;
                border: 1px solid #3f3f46;
                border-radius: 6px;
                color: #f4f4f5;
                padding: 4px;
                min-width: 150px;
            }
            QPushButton {
                background-color: #27272a;
                border: 1px solid #3f3f46;
                border-radius: 6px;
                color: #ffffff;
                padding: 6px 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #3f3f46;
            }
            #ConfirmBtn {
                background-color: #8b5cf6;
                border-color: #a78bfa;
            }
            #ConfirmBtn:hover {
                background-color: #7c3aed;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        title = QLabel("选择需要导出的图表元素：")
        title.setStyleSheet("font-weight: bold; font-size: 13px; color: #ffffff;")
        layout.addWidget(title)
        
        # Grid of checkboxes for elements
        grid_layout = QGridLayout()
        grid_layout.setSpacing(10)
        
        # Check defaults from parent preview settings if available
        pts_checked = parent.show_pts_chk.isChecked() if parent else True
        curve_checked = parent.show_curve_chk.isChecked() if parent else True
        ci_checked = parent.show_ci_chk.isChecked() if parent else True
        pi_checked = parent.show_pi_chk.isChecked() if parent else True
        grid_checked = parent.show_grid_chk.isChecked() if parent else True
        legend_checked = parent.show_legend_chk.isChecked() if parent else True

        self.chk_points = QCheckBox("导出实际数据点")
        self.chk_points.setChecked(pts_checked)
        self.chk_curve = QCheckBox("导出拟合曲线")
        self.chk_curve.setChecked(curve_checked)
        self.chk_ci = QCheckBox("导出 95% 置信带")
        self.chk_ci.setChecked(ci_checked)
        self.chk_pi = QCheckBox("导出 95% 预测带")
        self.chk_pi.setChecked(pi_checked)
        self.chk_grid = QCheckBox("显示网格背景线")
        self.chk_grid.setChecked(grid_checked)
        self.chk_legend = QCheckBox("显示图表图例")
        self.chk_legend.setChecked(legend_checked)
        self.chk_ticks = QCheckBox("保留坐标轴标签与数值")
        self.chk_ticks.setChecked(True)
        self.chk_title = QCheckBox("保留图表标题")
        self.chk_title.setChecked(True)
        
        eq_checked = parent.show_eq_chk.isChecked() if parent else True
        r2_checked = parent.show_r2_chk.isChecked() if parent else True
        self.chk_equation = QCheckBox("显示拟合公式")
        self.chk_equation.setChecked(eq_checked)
        self.chk_r2 = QCheckBox("显示决定系数 (R²)")
        self.chk_r2.setChecked(r2_checked)
        
        grid_layout.addWidget(self.chk_points, 0, 0)
        grid_layout.addWidget(self.chk_curve, 0, 1)
        grid_layout.addWidget(self.chk_ci, 1, 0)
        grid_layout.addWidget(self.chk_pi, 1, 1)
        grid_layout.addWidget(self.chk_grid, 2, 0)
        grid_layout.addWidget(self.chk_legend, 2, 1)
        grid_layout.addWidget(self.chk_ticks, 3, 0)
        grid_layout.addWidget(self.chk_title, 3, 1)
        grid_layout.addWidget(self.chk_equation, 4, 0)
        grid_layout.addWidget(self.chk_r2, 4, 1)

        
        layout.addLayout(grid_layout)
        
        # Separator line
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #2d2d34;")
        layout.addWidget(sep)
        
        # Selection for theme and DPI
        options_layout = QGridLayout()
        options_layout.setVerticalSpacing(8)
        options_layout.setHorizontalSpacing(10)
        
        options_layout.addWidget(QLabel("图表风格/背景："), 0, 0)
        self.cmb_theme = QComboBox()
        self.cmb_theme.addItem("学术发表白底风格", "light")
        self.cmb_theme.addItem("跟随软件暗色主题", "dark")
        self.cmb_theme.addItem("透明背景 PNG", "transparent")
        self.cmb_theme.setCurrentIndex(0) # Default to academic white
        options_layout.addWidget(self.cmb_theme, 0, 1)
        
        options_layout.addWidget(QLabel("图像分辨率 (DPI)："), 1, 0)
        self.cmb_dpi = QComboBox()
        self.cmb_dpi.addItem("300 DPI (高清/期刊印刷)", 300)
        self.cmb_dpi.addItem("600 DPI (超清/高质量发表)", 600)
        self.cmb_dpi.addItem("150 DPI (清晰/办公报告)", 150)
        self.cmb_dpi.addItem("100 DPI (普通/屏幕预览)", 100)
        self.cmb_dpi.setCurrentIndex(0) # Default to 300 DPI
        options_layout.addWidget(self.cmb_dpi, 1, 1)
        
        layout.addLayout(options_layout)
        
        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()
        
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        
        self.ok_btn = QPushButton("保存为...")
        self.ok_btn.setObjectName("ConfirmBtn")
        self.ok_btn.clicked.connect(self.accept)
        
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.ok_btn)
        layout.addLayout(btn_layout)
        
    def get_settings(self):
        return {
            'show_points': self.chk_points.isChecked(),
            'show_curve': self.chk_curve.isChecked(),
            'show_ci': self.chk_ci.isChecked(),
            'show_pi': self.chk_pi.isChecked(),
            'show_grid': self.chk_grid.isChecked(),
            'show_legend': self.chk_legend.isChecked(),
            'show_ticks': self.chk_ticks.isChecked(),
            'show_title': self.chk_title.isChecked(),
            'show_equation': self.chk_equation.isChecked(),
            'show_r2': self.chk_r2.isChecked(),
            'theme': self.cmb_theme.currentData(),
            'dpi': self.cmb_dpi.currentData()
        }



class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.current_df = None
        self.fit_results = None
        
        self.setWindowTitle("Regression analysis")
        self.setMinimumSize(1100, 750)
        
        # Set Window Icon
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
            
        self.setup_ui()
        self.apply_stylesheet()
        
        # Try to restore auto-saved session, fallback to demo data if none exists
        if not self.restore_autosave_session():
            self.load_demo_data()

    def setup_ui(self):
        # Main central widget
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)
        
        # Splitter to separate Sidebar and Main Panel
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)
        
        # =====================================================================
        # LEFT PANEL: DATA INPUT & SELECTORS
        # =====================================================================
        sidebar = QWidget()
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(10)
        
        # App title block
        title_frame = QFrame()
        title_frame.setObjectName("TitleFrame")
        title_layout = QVBoxLayout(title_frame)
        title_layout.setContentsMargins(10, 10, 10, 10)
        title_layout.setSpacing(2)
        
        app_title = QLabel("回归计算器")
        
        app_title.setStyleSheet("color: #ffffff; font-size: 18px; font-weight: bold;")
        app_subtitle = QLabel("输入数据，自动拟合、绘图与预测")
        app_subtitle.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        
        title_layout.addWidget(app_title)
        title_layout.addWidget(app_subtitle)
        sidebar_layout.addWidget(title_frame)
        
        # Data Input Tab Widget
        data_input_group = QGroupBox("数据输入")
        data_input_layout = QVBoxLayout(data_input_group)
        data_input_layout.setSpacing(8)
        
        self.data_tabs = QTabWidget()
        self.data_tabs.setObjectName("InputTabWidget")
        
        # Tab 1: Editable Table Grid
        table_tab = QWidget()
        table_tab_layout = QVBoxLayout(table_tab)
        table_tab_layout.setContentsMargins(0, 0, 0, 0)
        table_tab_layout.setSpacing(6)
        
        self.input_data_table = PasteTableWidget(50, 2)
        self.input_data_table.setStyleSheet("""
            QTableWidget {
                background-color: #18181b;
                gridline-color: #2d2d34;
                border: none;
                color: #e4e4e7;
            }
            QHeaderView::section {
                background-color: #202024;
                color: #a1a1aa;
                padding: 6px;
                border: 1px solid #2d2d34;
                font-weight: bold;
            }
            QTableWidget::item {
                padding: 6px;
            }
        """)
        self.input_data_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.input_data_table.horizontalHeader().setDefaultSectionSize(115)
        self.input_data_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.input_data_table.horizontalHeader().sectionDoubleClicked.connect(self.on_header_double_clicked)
        self.input_data_table.cellChanged.connect(self.on_input_table_cell_changed)
        table_tab_layout.addWidget(self.input_data_table)
        
        # Row of column management buttons
        col_btn_layout = QHBoxLayout()
        col_btn_layout.setContentsMargins(4, 0, 4, 4)
        
        self.add_col_btn = QPushButton("增加一列 (Add Column)")
        self.add_col_btn.clicked.connect(self.add_table_column)
        self.add_col_btn.setStyleSheet("font-size: 11px; padding: 4px;")
        
        self.remove_col_btn = QPushButton("删除末列 (Remove Column)")
        self.remove_col_btn.clicked.connect(self.remove_table_column)
        self.remove_col_btn.setStyleSheet("font-size: 11px; padding: 4px;")
        
        col_btn_layout.addWidget(self.add_col_btn)
        col_btn_layout.addWidget(self.remove_col_btn)
        
        table_tab_layout.addLayout(col_btn_layout)
        
        self.data_tabs.addTab(table_tab, "数据表格")
        
        # Tab 2: File Import
        file_tab = QWidget()
        file_layout = QVBoxLayout(file_tab)
        file_layout.setContentsMargins(4, 8, 4, 4)
        file_layout.setSpacing(8)
        
        file_select_layout = QHBoxLayout()
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        self.file_path_edit.setPlaceholderText("选择 CSV, TXT 或 Excel 文件...")
        
        self.browse_btn = QPushButton("浏览...")
        self.browse_btn.clicked.connect(self.browse_file)
        
        file_select_layout.addWidget(self.file_path_edit)
        file_select_layout.addWidget(self.browse_btn)
        
        file_layout.addLayout(file_select_layout)
        file_layout.addStretch()
        self.data_tabs.addTab(file_tab, "导入文件")
        
        # Tab 3: Image OCR Input
        ocr_tab = QWidget()
        ocr_layout = QVBoxLayout(ocr_tab)
        ocr_layout.setContentsMargins(4, 8, 4, 4)
        ocr_layout.setSpacing(8)
        
        ocr_select_layout = QHBoxLayout()
        self.ocr_path_edit = QLineEdit()
        self.ocr_path_edit.setReadOnly(True)
        self.ocr_path_edit.setPlaceholderText("选择包含表格的图片...")
        
        self.ocr_browse_btn = QPushButton("浏览...")
        self.ocr_browse_btn.clicked.connect(self.browse_ocr_image)
        
        ocr_select_layout.addWidget(self.ocr_path_edit)
        ocr_select_layout.addWidget(self.ocr_browse_btn)
        
        ocr_layout.addLayout(ocr_select_layout)
        
        # Thumbnail preview with border and dashed lines
        self.ocr_img_preview = QLabel("请选择图片以预览")
        self.ocr_img_preview.setAlignment(Qt.AlignCenter)
        self.ocr_img_preview.setStyleSheet("""
            border: 1px dashed #3f3f46;
            border-radius: 6px;
            color: #71717a;
            background-color: #18181b;
            padding: 4px;
        """)
        self.ocr_img_preview.setMinimumHeight(100)
        self.ocr_img_preview.setMaximumHeight(150)
        ocr_layout.addWidget(self.ocr_img_preview)
        
        # Select Engine layout
        engine_layout = QHBoxLayout()
        engine_label = QLabel("识别引擎:")
        engine_label.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.ocr_engine_combo = QComboBox()
        self.ocr_engine_combo.addItem("自动检测 (Auto)", "auto")
        
        # Check what is installed dynamically
        has_rapidocr = False
        try:
            # pyrefly: ignore [missing-import]
            from rapidocr_onnxruntime import RapidOCR
            has_rapidocr = True
        except ImportError:
            pass
            
        has_easyocr = False
        try:
            import easyocr
            has_easyocr = True
        except ImportError:
            pass
            
        if has_rapidocr:
            self.ocr_engine_combo.addItem("RapidOCR (轻量/推荐)", "rapidocr")
        else:
            self.ocr_engine_combo.addItem("RapidOCR (未安装)", "rapidocr_unavailable")
            
        if has_easyocr:
            self.ocr_engine_combo.addItem("EasyOCR (标准版)", "easyocr")
        else:
            self.ocr_engine_combo.addItem("EasyOCR (未安装)", "easyocr_unavailable")
            
        engine_layout.addWidget(engine_label)
        engine_layout.addWidget(self.ocr_engine_combo)
        ocr_layout.addLayout(engine_layout)
        
        self.ocr_run_btn = QPushButton("识别图片中的表格数据")
        self.ocr_run_btn.setEnabled(False)
        self.ocr_run_btn.clicked.connect(self.run_ocr_recognition)
        ocr_layout.addWidget(self.ocr_run_btn)

        
        # Reconstruct edit block
        ocr_res_label = QLabel("识别结果预览（可手动修改）：")
        ocr_res_label.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        ocr_layout.addWidget(ocr_res_label)
        
        self.ocr_result_edit = QTextEdit()
        self.ocr_result_edit.setPlaceholderText("识别到的数据将显示在此处，支持手动编辑...")
        ocr_layout.addWidget(self.ocr_result_edit)
        
        self.data_tabs.addTab(ocr_tab, "图像识别")
        
        data_input_layout.addWidget(self.data_tabs)
        
        # Action to parse the data
        self.parse_btn = QPushButton("分析并载入数据")
        self.parse_btn.setObjectName("ParseButton")
        self.parse_btn.clicked.connect(self.parse_data)
        data_input_layout.addWidget(self.parse_btn)
        
        sidebar_layout.addWidget(data_input_group)
        
        # Column Variable Selectors
        self.variables_group = QGroupBox("回归变量与模型选择")
        vars_layout = QGridLayout(self.variables_group)
        vars_layout.setVerticalSpacing(8)
        vars_layout.setHorizontalSpacing(8)
        
        vars_layout.addWidget(QLabel("自变量 X (自变量):"), 0, 0)
        self.x_combobox = QComboBox()
        self.x_combobox.currentIndexChanged.connect(self.on_x_changed)
        vars_layout.addWidget(self.x_combobox, 0, 1)
        
        vars_layout.addWidget(QLabel("因变量 Y (可多选):"), 1, 0, Qt.AlignTop)
        self.y_list_widget = QListWidget()
        self.y_list_widget.setMaximumHeight(100)
        self.y_list_widget.setStyleSheet("""
            QListWidget {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-radius: 6px;
                color: #f4f4f5;
                padding: 4px;
            }
            QListWidget::item {
                padding: 4px;
                color: #e4e4e7;
            }
            QListWidget::item:hover {
                background-color: #27272a;
            }
            QListWidget::item:selected {
                background-color: #8b5cf6;
                color: #ffffff;
            }
        """)
        self.y_list_widget.itemChanged.connect(self.on_y_item_changed)
        vars_layout.addWidget(self.y_list_widget, 1, 1)
        
        vars_layout.addWidget(QLabel("回归分析模型:"), 2, 0)
        self.model_combobox = QComboBox()
        self.model_combobox.addItem("线性回归 (Linear)", regression.MODEL_LINEAR)
        self.model_combobox.addItem("对数回归 (Logarithmic)", regression.MODEL_LOGARITHMIC)
        self.model_combobox.addItem("指数回归 (Exponential)", regression.MODEL_EXPONENTIAL)
        self.model_combobox.addItem("幂函数回归 (Power)", regression.MODEL_POWER)
        self.model_combobox.addItem("二次多项式回归 (Quadratic)", regression.MODEL_QUADRATIC)
        self.model_combobox.addItem("三次样条插值 (Cubic Spline)", regression.MODEL_SPLINE)
        vars_layout.addWidget(self.model_combobox, 2, 1)
        
        sidebar_layout.addWidget(self.variables_group)
        self.variables_group.setEnabled(False) # Enable after data parsed
        
        # Plot Preview & Style Settings Group
        self.preview_group = QGroupBox("预览图与样式设置")
        preview_layout = QGridLayout(self.preview_group)
        preview_layout.setVerticalSpacing(8)
        preview_layout.setHorizontalSpacing(8)
        
        self.show_pts_chk = QCheckBox("数据点")
        self.show_pts_chk.setChecked(True)
        self.show_pts_chk.stateChanged.connect(self.refresh_preview_plots)
        
        self.show_curve_chk = QCheckBox("拟合曲线")
        self.show_curve_chk.setChecked(True)
        self.show_curve_chk.stateChanged.connect(self.refresh_preview_plots)
        
        self.show_ci_chk = QCheckBox("95%置信带")
        self.show_ci_chk.setChecked(True)
        self.show_ci_chk.stateChanged.connect(self.refresh_preview_plots)
        
        self.show_pi_chk = QCheckBox("95%预测带")
        self.show_pi_chk.setChecked(True)
        self.show_pi_chk.stateChanged.connect(self.refresh_preview_plots)
        
        self.show_grid_chk = QCheckBox("网格线")
        self.show_grid_chk.setChecked(True)
        self.show_grid_chk.stateChanged.connect(self.refresh_preview_plots)
        
        self.show_legend_chk = QCheckBox("图例")
        self.show_legend_chk.setChecked(True)
        self.show_legend_chk.stateChanged.connect(self.refresh_preview_plots)
        
        self.show_eq_chk = QCheckBox("显示拟合公式")
        self.show_eq_chk.setChecked(True)
        self.show_eq_chk.stateChanged.connect(self.refresh_preview_plots)
        
        self.show_r2_chk = QCheckBox("显示决定系数 (R²)")
        self.show_r2_chk.setChecked(True)
        self.show_r2_chk.stateChanged.connect(self.refresh_preview_plots)
        
        preview_layout.addWidget(self.show_pts_chk, 0, 0)
        preview_layout.addWidget(self.show_curve_chk, 0, 1)
        preview_layout.addWidget(self.show_ci_chk, 1, 0)
        preview_layout.addWidget(self.show_pi_chk, 1, 1)
        preview_layout.addWidget(self.show_grid_chk, 2, 0)
        preview_layout.addWidget(self.show_legend_chk, 2, 1)
        preview_layout.addWidget(self.show_eq_chk, 3, 0)
        preview_layout.addWidget(self.show_r2_chk, 3, 1)
        
        # Color & Style Dropdowns
        preview_layout.addWidget(QLabel("数据点颜色:"), 4, 0)
        self.pt_color_combo = QComboBox()
        self.pt_color_combo.addItem("薰衣草紫", "#a78bfa")
        self.pt_color_combo.addItem("天空湛蓝", "#3b82f6")
        self.pt_color_combo.addItem("翡翠嫩绿", "#10b981")
        self.pt_color_combo.addItem("玫瑰粉红", "#f43f5e")
        self.pt_color_combo.addItem("活力鲜橙", "#f97316")
        self.pt_color_combo.addItem("曜石深灰", "#4b5563")
        self.pt_color_combo.currentIndexChanged.connect(self.refresh_preview_plots)
        preview_layout.addWidget(self.pt_color_combo, 4, 1)
        
        preview_layout.addWidget(QLabel("拟合线颜色:"), 5, 0)
        self.line_color_combo = QComboBox()
        self.line_color_combo.addItem("极光青色", "#06b6d4")
        self.line_color_combo.addItem("森林翠绿", "#16a34a")
        self.line_color_combo.addItem("皇家深紫", "#8b5cf6")
        self.line_color_combo.addItem("烈焰火红", "#ef4444")
        self.line_color_combo.addItem("琥珀金黄", "#d97706")
        self.line_color_combo.currentIndexChanged.connect(self.refresh_preview_plots)
        preview_layout.addWidget(self.line_color_combo, 5, 1)
        
        preview_layout.addWidget(QLabel("拟合线线型:"), 6, 0)
        self.line_style_combo = QComboBox()
        self.line_style_combo.addItem("实线 ──", "-")
        self.line_style_combo.addItem("虚线 ┈┈", "--")
        self.line_style_combo.addItem("点划线 ─·─", "-.")
        self.line_style_combo.addItem("细点线 ····", ":")
        self.line_style_combo.currentIndexChanged.connect(self.refresh_preview_plots)
        preview_layout.addWidget(self.line_style_combo, 6, 1)

        # Custom Title Input
        preview_layout.addWidget(QLabel("自定义图表标题:"), 7, 0)
        self.chart_title_input = QLineEdit()
        self.chart_title_input.setPlaceholderText("默认标题（留空自动生成）")
        self.chart_title_input.textChanged.connect(self.refresh_preview_plots)
        preview_layout.addWidget(self.chart_title_input, 7, 1)
        
        sidebar_layout.addWidget(self.preview_group)
        self.preview_group.setEnabled(False) # Enable after data parsed
        
        # Fit Regression Button
        self.calculate_btn = QPushButton("运行回归分析")
        self.calculate_btn.setObjectName("CalculateButton")
        self.calculate_btn.clicked.connect(self.calculate_regression)
        sidebar_layout.addWidget(self.calculate_btn)
        self.calculate_btn.setEnabled(False)
        
        # Demo & Clear Options
        action_layout = QHBoxLayout()
        self.demo_btn = QPushButton("加载示例")
        self.demo_btn.clicked.connect(self.load_demo_data)
        
        self.clear_btn = QPushButton("清空")
        self.clear_btn.clicked.connect(self.clear_all)
        
        action_layout.addWidget(self.demo_btn)
        action_layout.addWidget(self.clear_btn)
        sidebar_layout.addLayout(action_layout)
        
        # Sidebar Status Bar
        self.sidebar_status = QLabel("就绪")
        self.sidebar_status.setWordWrap(True)
        self.sidebar_status.setStyleSheet("color: #71717a; font-size: 11px;")
        sidebar_layout.addWidget(self.sidebar_status)
        
        sidebar_layout.addStretch(1)
        
        # Wrap sidebar in a scroll area to handle vertical height gracefully
        sidebar_scroll = QScrollArea()
        sidebar_scroll.setWidgetResizable(True)
        sidebar_scroll.setFrameShape(QFrame.NoFrame)
        sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sidebar_scroll.setStyleSheet("background-color: #121214; border: none;")
        sidebar_scroll.setWidget(sidebar)
        
        sidebar_scroll.setMinimumWidth(325)
        sidebar_scroll.setMaximumWidth(410)
        splitter.addWidget(sidebar_scroll)
        
        # =====================================================================
        # RIGHT PANEL: STATS & PLOT DASHBOARD
        # =====================================================================
        main_panel = QWidget()
        main_panel_layout = QVBoxLayout(main_panel)
        main_panel_layout.setContentsMargins(0, 0, 0, 0)
        main_panel_layout.setSpacing(10)
        
        # Active Y Selector Bar for details view
        self.active_y_bar = QFrame()
        self.active_y_bar.setObjectName("ActiveYBar")
        self.active_y_bar.setStyleSheet("""
            #ActiveYBar {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-radius: 8px;
                padding: 6px;
            }
        """)
        active_y_layout = QHBoxLayout(self.active_y_bar)
        active_y_layout.setContentsMargins(12, 4, 12, 4)
        active_y_layout.setSpacing(10)
        
        self.active_y_label = QLabel("查看指标详情与预测的系列:")
        self.active_y_label.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 12px;")
        
        self.active_y_combo = QComboBox()
        self.active_y_combo.setMinimumWidth(150)
        self.active_y_combo.currentIndexChanged.connect(self.on_active_y_changed)
        
        active_y_layout.addWidget(self.active_y_label)
        active_y_layout.addWidget(self.active_y_combo)
        active_y_layout.addStretch()
        
        main_panel_layout.addWidget(self.active_y_bar)
        self.active_y_bar.setVisible(False) # Hide by default
        
        # Tab Widget for Analysis and Prediction/Diagnostics
        self.main_tabs = QTabWidget()
        self.main_tabs.setObjectName("MainTabWidget")
        
        # -------------------------------------------------------------
        # TAB 1: DASHBOARD
        # -------------------------------------------------------------
        tab_dashboard = QWidget()
        dash_layout = QVBoxLayout(tab_dashboard)
        dash_layout.setContentsMargins(6, 10, 6, 6)
        dash_layout.setSpacing(10)
        
        # Top Row: Metric Cards
        metrics_layout = QHBoxLayout()
        self.card_rsq = MetricCard("决定系数 R²", "--", "拟合优度")
        self.card_corr = MetricCard("相关系数 r", "--", "关联强度")
        self.card_pval = MetricCard("显著性 p-value", "--", "统计显著性")
        self.card_formula = MetricCard("回归方程", "--", "拟合模型")
        
        metrics_layout.addWidget(self.card_rsq)
        metrics_layout.addWidget(self.card_corr)
        metrics_layout.addWidget(self.card_pval)
        metrics_layout.addWidget(self.card_formula)
        dash_layout.addLayout(metrics_layout)
        
        # Center Row: Matplotlib Chart Canvas
        chart_frame = QFrame()
        chart_frame.setStyleSheet("background-color: #202024; border: 1px solid #2d2d34; border-radius: 8px;")
        chart_layout = QVBoxLayout(chart_frame)
        chart_layout.setContentsMargins(4, 4, 4, 4)
        
        # Custom title bar for the chart containing reset zoom and save options
        chart_header = QHBoxLayout()
        chart_header.setContentsMargins(10, 6, 10, 2)
        chart_title = QLabel("拟合曲线与置信区间 (Confidence Bands)")
        chart_title.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 13px;")
        
        self.save_plot_btn = QPushButton("保存图表")
        self.save_plot_btn.setFixedWidth(80)
        self.save_plot_btn.setStyleSheet("font-size: 11px; padding: 4px;")
        self.save_plot_btn.clicked.connect(self.save_regression_plot)
        self.save_plot_btn.setEnabled(False)
        
        chart_header.addWidget(chart_title)
        chart_header.addStretch()
        chart_header.addWidget(self.save_plot_btn)
        chart_layout.addLayout(chart_header)
        
        self.plot_canvas = MapplotCanvas(width=6, height=4)
        chart_layout.addWidget(self.plot_canvas)
        dash_layout.addWidget(chart_frame, 3) # Give chart higher vertical priority
        
        # Bottom Row: Stats Details Table
        table_frame = QFrame()
        table_frame.setStyleSheet("background-color: #202024; border: 1px solid #2d2d34; border-radius: 8px;")
        table_layout = QVBoxLayout(table_frame)
        table_layout.setContentsMargins(8, 8, 8, 8)
        table_layout.setSpacing(6)
        
        table_title = QLabel("回归系数与统计指标")
        table_title.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 12px;")
        table_layout.addWidget(table_title)
        
        self.stats_table = QTableWidget(2, 5) # Slope and Intercept x 5 metrics
        self.stats_table.setHorizontalHeaderLabels([
            "系数类型", "估计值 (Estimate)", "标准误 (Std. Error)", "t-value", "p-value"
        ])
        # Table stylesheet
        self.stats_table.setStyleSheet("""
            QTableWidget {
                background-color: #18181b;
                gridline-color: #2d2d34;
                border: none;
                color: #e4e4e7;
            }
            QHeaderView::section {
                background-color: #202024;
                color: #a1a1aa;
                padding: 6px;
                border: 1px solid #2d2d34;
                font-weight: bold;
            }
            QTableWidget::item {
                padding: 6px;
            }
        """)
        self.stats_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.stats_table.verticalHeader().setVisible(False)
        table_layout.addWidget(self.stats_table)
        
        dash_layout.addWidget(table_frame, 1) # Lower vertical priority
        
        self.main_tabs.addTab(tab_dashboard, "回归模型分析")
        
        # -------------------------------------------------------------
        # TAB 2: DIAGNOSTICS & PREDICTIONS
        # -------------------------------------------------------------
        tab_diagnose = QWidget()
        diag_layout = QHBoxLayout(tab_diagnose)
        diag_layout.setContentsMargins(6, 10, 6, 6)
        diag_layout.setSpacing(10)
        
        # Left Side of tab 2: Predictions Widget & Export
        left_diag_layout = QVBoxLayout()
        left_diag_layout.setSpacing(10)
        
        # Prediction Card
        pred_card = QFrame()
        pred_card.setStyleSheet("background-color: #202024; border: 1px solid #2d2d34; border-radius: 8px;")
        pred_card_layout = QVBoxLayout(pred_card)
        pred_card_layout.setContentsMargins(12, 12, 12, 12)
        pred_card_layout.setSpacing(10)
        
        pred_title = QLabel("数据预测工具 (Predictor)")
        pred_title.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 13px;")
        pred_card_layout.addWidget(pred_title)
        
        pred_form = QHBoxLayout()
        self.pred_x_label = QLabel("输入自变量 X 的值:")
        self.pred_x_input = QDoubleSpinBox()
        self.pred_x_input.setDecimals(4)
        self.pred_x_input.setRange(-999999999, 999999999)
        self.pred_x_input.setValue(0.0)
        
        self.pred_btn = QPushButton("计算预测值")
        self.pred_btn.setObjectName("PredictButton")
        self.pred_btn.clicked.connect(self.calculate_prediction)
        self.pred_btn.setEnabled(False)
        
        pred_form.addWidget(self.pred_x_label)
        pred_form.addWidget(self.pred_x_input)
        pred_form.addWidget(self.pred_btn)
        pred_card_layout.addLayout(pred_form)
        
        self.pred_results_lbl = QLabel("请输入数据并运行回归后，在此输入自变量的值以求取预测区间。")
        self.pred_results_lbl.setWordWrap(True)
        self.pred_results_lbl.setStyleSheet("color: #a1a1aa; font-size: 12px; line-height: 18px;")
        pred_card_layout.addWidget(self.pred_results_lbl)
        pred_card_layout.addStretch()
        
        left_diag_layout.addWidget(pred_card, 2)
        
        # Export Actions Card
        export_card = QFrame()
        export_card.setStyleSheet("background-color: #202024; border: 1px solid #2d2d34; border-radius: 8px;")
        export_layout = QVBoxLayout(export_card)
        export_layout.setContentsMargins(12, 12, 12, 12)
        export_layout.setSpacing(10)
        
        export_title = QLabel("结果报告与数据导出")
        export_title.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 13px;")
        export_layout.addWidget(export_title)
        
        export_btn_layout = QGridLayout()
        export_btn_layout.setSpacing(8)
        
        self.export_report_btn = QPushButton("导出分析报告 (.txt)")
        self.export_report_btn.clicked.connect(self.export_full_report)
        self.export_report_btn.setEnabled(False)
        
        self.export_data_btn = QPushButton("导出拟合数据 (.csv)")
        self.export_data_btn.clicked.connect(self.export_fitted_data)
        self.export_data_btn.setEnabled(False)
        
        self.save_resid_plot_btn = QPushButton("保存残差图")
        self.save_resid_plot_btn.clicked.connect(self.save_residuals_plot)
        self.save_resid_plot_btn.setEnabled(False)
        
        export_btn_layout.addWidget(self.export_report_btn, 0, 0)
        export_btn_layout.addWidget(self.export_data_btn, 0, 1)
        export_btn_layout.addWidget(self.save_resid_plot_btn, 1, 0, 1, 2)
        
        export_layout.addLayout(export_btn_layout)
        left_diag_layout.addWidget(export_card, 1)
        
        diag_layout.addLayout(left_diag_layout, 1)
        
        # Right Side of tab 2: Residuals Plot Widget
        resid_frame = QFrame()
        resid_frame.setStyleSheet("background-color: #202024; border: 1px solid #2d2d34; border-radius: 8px;")
        resid_layout = QVBoxLayout(resid_frame)
        resid_layout.setContentsMargins(4, 4, 4, 4)
        
        resid_header = QHBoxLayout()
        resid_header.setContentsMargins(10, 6, 10, 2)
        resid_title = QLabel("残差诊断图 (Residuals vs Fitted)")
        resid_title.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 13px;")
        resid_header.addWidget(resid_title)
        resid_layout.addLayout(resid_header)
        
        self.resid_canvas = MapplotCanvas(width=5, height=4)
        resid_layout.addWidget(self.resid_canvas)
        diag_layout.addWidget(resid_frame, 1)
        
        self.main_tabs.addTab(tab_diagnose, "残差诊断与预测")
        

        
        main_panel_layout.addWidget(self.main_tabs)
        splitter.addWidget(main_panel)
        
        # Set splitter sizes (sidebar gets 30%, main panel 70%)
        splitter.setSizes([320, 780])

    def apply_stylesheet(self):
        # Premium glassmorphic QSS stylesheet
        self.setStyleSheet("""
            QMainWindow {
                background-color: #121214;
            }
            
            QGroupBox {
                border: 1px solid #2d2d34;
                border-radius: 8px;
                margin-top: 12px;
                font-weight: bold;
                color: #ffffff;
                padding-top: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                padding: 0 4px;
                background-color: #121214;
            }
            
            #TitleFrame {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-radius: 8px;
            }
            
            QLabel {
                color: #e4e4e7;
                font-size: 12px;
            }
            
            QTextEdit, QLineEdit {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-radius: 6px;
                color: #f4f4f5;
                padding: 6px;
                selection-background-color: #8b5cf6;
            }
            QTableWidget QLineEdit {
                padding: 0px 4px;
                border: 1px solid #8b5cf6;
                border-radius: 0px;
                background-color: #18181b;
            }
            QTextEdit:focus, QLineEdit:focus {
                border-color: #8b5cf6;
            }
            
            QComboBox {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-radius: 6px;
                color: #f4f4f5;
                padding: 5px;
                min-width: 120px;
            }
            QComboBox:focus, QComboBox:hover {
                border-color: #8b5cf6;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none; /* Can add a small arrow shape if needed */
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #a1a1aa;
                margin-right: 8px;
            }
            QComboBox QAbstractItemView {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                selection-background-color: #8b5cf6;
                selection-color: #ffffff;
                color: #f4f4f5;
            }
            
            QDoubleSpinBox {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-radius: 6px;
                color: #f4f4f5;
                padding: 5px;
                min-width: 100px;
            }
            QDoubleSpinBox:focus {
                border-color: #8b5cf6;
            }
            
            QCheckBox {
                color: #e4e4e7;
                font-size: 11px;
                spacing: 5px;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
            
            QPushButton {
                background-color: #27272a;
                border: 1px solid #3f3f46;
                border-radius: 6px;
                color: #ffffff;
                padding: 6px 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #3f3f46;
                border-color: #52525b;
            }
            QPushButton:pressed {
                background-color: #18181b;
            }
            QPushButton:disabled {
                background-color: #18181b;
                border-color: #27272a;
                color: #52525b;
            }
            
            #ParseButton {
                background-color: #3f3f46;
                border-color: #52525b;
            }
            #ParseButton:hover {
                background-color: #52525b;
                border-color: #71717a;
            }
            
            #CalculateButton, #PredictButton {
                background-color: #8b5cf6;
                border-color: #a78bfa;
                color: #ffffff;
                font-weight: bold;
                padding: 8px 16px;
            }
            #CalculateButton:hover, #PredictButton:hover {
                background-color: #7c3aed;
                border-color: #c084fc;
            }
            #CalculateButton:pressed, #PredictButton:pressed {
                background-color: #6d28d9;
            }
            #CalculateButton:disabled, #PredictButton:disabled {
                background-color: #2e1e4f;
                border-color: #3b2063;
                color: #7c728a;
            }
            
            QTabWidget::pane {
                border: none;
                background-color: #121214;
            }
            
            #InputTabWidget::tab-bar {
                left: 0px;
            }
            #InputTabWidget QTabBar::tab {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                padding: 6px 12px;
                color: #a1a1aa;
                margin-right: 2px;
            }
            #InputTabWidget QTabBar::tab:selected {
                background-color: #202024;
                color: #ffffff;
                border-bottom: 1px solid #202024;
            }
            
            #MainTabWidget QTabBar::tab {
                background-color: #18181b;
                border: 1px solid #2d2d34;
                border-bottom: none;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                padding: 10px 20px;
                color: #a1a1aa;
                font-weight: bold;
                margin-right: 4px;
            }
            #MainTabWidget QTabBar::tab:hover {
                color: #f4f4f5;
            }
            #MainTabWidget QTabBar::tab:selected {
                background-color: #202024;
                border-bottom: 2px solid #8b5cf6;
                color: #ffffff;
            }
            
            QScrollBar:vertical {
                border: none;
                background: #18181b;
                width: 8px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #3f3f46;
                min-height: 20px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: #52525b;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                border: none;
                background: none;
            }
        """)

    # =====================================================================
    # EVENT HANDLERS / DATA PIPELINE
    # =====================================================================
    
    def browse_file(self):
        file_filter = "数据文件 (*.csv *.txt *.xlsx *.xls)"
        file_path, _ = QFileDialog.getOpenFileName(self, "选择数据文件", "", file_filter)
        if file_path:
            self.file_path_edit.setText(file_path)
            self.sidebar_status.setText(f"已选择文件: {os.path.basename(file_path)}")

    def browse_ocr_image(self):
        file_filter = "图像文件 (*.png *.jpg *.jpeg *.bmp)"
        file_path, _ = QFileDialog.getOpenFileName(self, "选择表格图像", "", file_filter)
        if file_path:
            self.ocr_path_edit.setText(file_path)
            self.sidebar_status.setText(f"已选择图片: {os.path.basename(file_path)}")
            # Show a thumbnail preview in the label
            pixmap = QPixmap(file_path)
            if not pixmap.isNull():
                scaled_pixmap = pixmap.scaled(QSize(250, 110), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.ocr_img_preview.setPixmap(scaled_pixmap)
            else:
                self.ocr_img_preview.setText("图片加载失败")
            self.ocr_run_btn.setEnabled(True)

    def run_ocr_recognition(self):
        file_path = self.ocr_path_edit.text()
        if not file_path:
            return
            
        engine_type = self.ocr_engine_combo.currentData()
        if "unavailable" in engine_type:
            engine_name = "RapidOCR" if "rapidocr" in engine_type else "EasyOCR"
            QMessageBox.warning(self, "引擎未安装", f"选定的 OCR 引擎 ({engine_name}) 在当前 Python 环境中未安装，请先使用 pip 进行安装。")
            return
            
        self.ocr_run_btn.setEnabled(False)
        self.ocr_run_btn.setText("正在识别中，请稍候...")
        self.sidebar_status.setText("正在执行本地 OCR 识别并重构表格...")
        
        self.ocr_worker = OCRWorker(file_path, engine_type)
        self.ocr_worker.finished.connect(self.on_ocr_finished)
        self.ocr_worker.error.connect(self.on_ocr_error)
        self.ocr_worker.start()


    def on_ocr_finished(self, text):
        self.ocr_result_edit.setText(text)
        self.ocr_run_btn.setEnabled(True)
        self.ocr_run_btn.setText("识别图片中的表格数据")
        self.sidebar_status.setText("OCR 识别并重构完成！")

    def on_ocr_error(self, err_msg):
        QMessageBox.critical(self, "OCR 识别出错", f"发生错误:\n{err_msg}\n\n可能原因: 首次使用需要联网下载约 100MB OCR 模型，或者本地硬件驱动不支持。")
        self.ocr_run_btn.setEnabled(True)
        self.ocr_run_btn.setText("识别图片中的表格数据")
        self.sidebar_status.setText(f"OCR 识别失败: {err_msg}")

    def parse_data(self):
        try:
            # Check active tab to load text, file, or OCR
            if self.data_tabs.currentIndex() == 0:
                # Table Grid tab
                data = []
                headers = []
                for c in range(self.input_data_table.columnCount()):
                    header_item = self.input_data_table.horizontalHeaderItem(c)
                    headers.append(header_item.text() if header_item else f"Column_{c}")
                
                for r in range(self.input_data_table.rowCount()):
                    row_data = []
                    is_empty = True
                    for c in range(self.input_data_table.columnCount()):
                        item = self.input_data_table.item(r, c)
                        val = item.text().strip() if item else ""
                        row_data.append(val)
                        if val:
                            is_empty = False
                    if not is_empty:
                        data.append(row_data)
                
                if not data:
                    raise ValueError("表格为空，请输入数据。")
                    
                df = pd.DataFrame(data, columns=headers)
                # Convert to numeric
                for col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
                self.current_df = df.dropna(how='all')
                
            elif self.data_tabs.currentIndex() == 1:
                # File import tab
                file_path = self.file_path_edit.text()
                if not file_path:
                    raise ValueError("请先选择一个数据文件。")
                
                ext = os.path.splitext(file_path)[1].lower()
                if ext in ['.xlsx', '.xls']:
                    self.current_df = pd.read_excel(file_path)
                else:
                    self.current_df = pd.read_csv(file_path, sep=None, engine='python')
                    
                # Clean and check dataframe
                for col in self.current_df.columns:
                    self.current_df[col] = pd.to_numeric(self.current_df[col], errors='coerce')
                self.current_df = self.current_df.dropna(how='all')
                
                if self.current_df.empty:
                    raise ValueError("导入的文件中没有找到有效的数值数据。")
            else:
                # OCR tab
                text = self.ocr_result_edit.toPlainText()
                self.current_df = regression.parse_input_data(text)

            
            # Populate dropdown lists and list widget
            self.sync_selectors_with_table()
                
            self.variables_group.setEnabled(True)
            self.preview_group.setEnabled(True)
            self.calculate_btn.setEnabled(True)
            self.sidebar_status.setText(f"成功解析数据！共 {len(self.current_df)} 行，{len(self.current_df.columns)} 列。")
            
            # Populate data table preview
            if self.data_tabs.currentIndex() != 0:
                self.update_input_data_table()
                self.data_tabs.setCurrentIndex(0)
            
        except Exception as e:
            QMessageBox.critical(self, "数据解析错误", f"解析失败: {str(e)}")
            self.sidebar_status.setText(f"错误: {str(e)}")
            self.variables_group.setEnabled(False)
            self.preview_group.setEnabled(False)
            self.calculate_btn.setEnabled(False)

    def get_selected_y_columns(self):
        selected = []
        for i in range(self.y_list_widget.count()):
            item = self.y_list_widget.item(i)
            if item.checkState() == Qt.Checked:
                selected.append(item.text())
        return selected

    def sync_selectors_with_table(self):
        if self.current_df is None:
            cols = []
            for c in range(self.input_data_table.columnCount()):
                h_item = self.input_data_table.horizontalHeaderItem(c)
                cols.append(h_item.text() if h_item else f"Column_{c}")
        else:
            cols = list(self.current_df.columns)
            
        # 1. Update X combobox
        curr_x = self.x_combobox.currentText()
        self.x_combobox.blockSignals(True)
        self.x_combobox.clear()
        self.x_combobox.addItems(cols)
        if curr_x in cols:
            self.x_combobox.setCurrentText(curr_x)
        elif len(cols) >= 1:
            self.x_combobox.setCurrentIndex(0)
        self.x_combobox.blockSignals(False)
        
        # 2. Update Y list widget
        curr_selected_ys = self.get_selected_y_columns()
        new_x = self.x_combobox.currentText()
        valid_ys = [y for y in curr_selected_ys if y in cols and y != new_x]
        if not valid_ys and len(cols) >= 2:
            for col in cols:
                if col != new_x:
                    valid_ys = [col]
                    break
                    
        self.update_y_list_widget(cols, valid_ys)

    def add_table_column(self):
        col_count = self.input_data_table.columnCount()
        next_col_idx = col_count + 1
        self.input_data_table.insertColumn(col_count)
        
        # Set horizontal header label
        new_header = f"Y{next_col_idx - 1} (因变量)"
        self.input_data_table.setHorizontalHeaderItem(col_count, QTableWidgetItem(new_header))
        
        # Populate empty items
        self.input_data_table.blockSignals(True)
        for r in range(self.input_data_table.rowCount()):
            item = QTableWidgetItem("")
            item.setTextAlignment(Qt.AlignCenter)
            self.input_data_table.setItem(r, col_count, item)
        self.input_data_table.blockSignals(False)
        
        # Force a parse to update the DataFrame and selectors
        self.on_input_table_cell_changed(0, col_count)

    def remove_table_column(self):
        col_count = self.input_data_table.columnCount()
        if col_count > 2: # Keep at least 2 columns
            self.input_data_table.removeColumn(col_count - 1)
            # Force a parse to update the DataFrame and selectors
            self.on_input_table_cell_changed(0, col_count - 2)

    def update_y_list_widget(self, columns, selected_ys=None):
        self.y_list_widget.blockSignals(True)
        self.y_list_widget.clear()
        x_col = self.x_combobox.currentText()
        for col in columns:
            if col == x_col:
                continue
            item = QListWidgetItem(col)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            if selected_ys and col in selected_ys:
                item.setCheckState(Qt.Checked)
            else:
                item.setCheckState(Qt.Unchecked)
            self.y_list_widget.addItem(item)
        self.y_list_widget.blockSignals(False)

    def on_x_changed(self):
        # Update Y list widget to filter out the new X variable
        if self.current_df is None:
            cols = []
            for c in range(self.input_data_table.columnCount()):
                h_item = self.input_data_table.horizontalHeaderItem(c)
                cols.append(h_item.text() if h_item else f"Column_{c}")
        else:
            cols = list(self.current_df.columns)
            
        curr_selected_ys = self.get_selected_y_columns()
        new_x = self.x_combobox.currentText()
        valid_ys = [y for y in curr_selected_ys if y in cols and y != new_x]
        if not valid_ys and len(cols) >= 2:
            for col in cols:
                if col != new_x:
                    valid_ys = [col]
                    break
                    
        self.update_y_list_widget(cols, valid_ys)
        self.clear_regression_results()

    def clear_regression_results(self):
        self.fit_results = None
        self.save_plot_btn.setEnabled(False)
        self.save_resid_plot_btn.setEnabled(False)
        self.export_report_btn.setEnabled(False)
        self.export_data_btn.setEnabled(False)
        self.pred_btn.setEnabled(False)
        
        self.active_y_combo.blockSignals(True)
        self.active_y_combo.clear()
        self.active_y_combo.blockSignals(False)
        self.active_y_bar.setVisible(False)
        
        # Reset metric cards
        self.card_rsq.update_values("--", "等待计算")
        self.card_corr.update_values("--", "等待计算")
        self.card_pval.update_values("--", "等待计算")
        self.card_formula.update_values("--", "等待计算")
        
        # Clear plots
        self.plot_canvas.axes.clear()
        self.plot_canvas.axes.text(0.5, 0.5, "等待输入数据以绘制曲线", ha='center', va='center', color='#a1a1aa')
        self.plot_canvas.draw()
        
        self.resid_canvas.axes.clear()
        self.resid_canvas.axes.text(0.5, 0.5, "等待输入数据以绘制残差图", ha='center', va='center', color='#a1a1aa')
        self.resid_canvas.draw()
        
        # Clear table
        self.stats_table.clearContents()
        self.stats_table.setRowCount(0)
        
        # Reset predictor text
        self.pred_results_lbl.setText("请输入数据并运行回归后，在此输入自变量的值以求取预测区间。")

    def auto_save_session(self):
        try:
            if self.current_df is None or self.current_df.empty:
                return
                
            if getattr(sys, 'frozen', False):
                app_dir = os.path.dirname(sys.executable)
            else:
                app_dir = os.path.dirname(os.path.abspath(__file__))
            
            # Save CSV data
            backup_csv = os.path.join(app_dir, "autosave_data.csv")
            self.current_df.to_csv(backup_csv, index=False, encoding='utf-8-sig')
            
            # Save JSON metadata
            import json
            backup_json = os.path.join(app_dir, "autosave_meta.json")
            meta = {
                "x_col": self.x_combobox.currentText(),
                "selected_ys": self.get_selected_y_columns(),
                "model_type": self.model_combobox.currentData(),
                "custom_chart_title": self.chart_title_input.text()
            }
            with open(backup_json, 'w', encoding='utf-8') as f:
                json.dump(meta, f, ensure_ascii=False, indent=4)
                
        except Exception as e:
            print(f"自动保存会话失败: {e}")

    def restore_autosave_session(self):
        try:
            if getattr(sys, 'frozen', False):
                app_dir = os.path.dirname(sys.executable)
            else:
                app_dir = os.path.dirname(os.path.abspath(__file__))
            
            backup_csv = os.path.join(app_dir, "autosave_data.csv")
            backup_json = os.path.join(app_dir, "autosave_meta.json")
            
            if not os.path.exists(backup_csv):
                return False
                
            # 1. Load CSV data
            self.current_df = pd.read_csv(backup_csv)
            self.update_input_data_table()
            self.data_tabs.setCurrentIndex(0) # Select table tab
            
            # 2. Parse data to enable controls and sync
            self.parse_data()
            
            # 3. Load metadata if exists
            if os.path.exists(backup_json):
                import json
                with open(backup_json, 'r', encoding='utf-8') as f:
                    meta = json.load(f)
                
                # Restore X selection
                x_col = meta.get("x_col")
                if x_col and x_col in self.current_df.columns:
                    self.x_combobox.setCurrentText(x_col)
                
                # Restore Model selection
                model_type = meta.get("model_type")
                if model_type:
                    index = self.model_combobox.findData(model_type)
                    if index != -1:
                        self.model_combobox.setCurrentIndex(index)
                        
                # Restore Y selections
                selected_ys = meta.get("selected_ys", [])
                self.update_y_list_widget(list(self.current_df.columns), selected_ys)
                
                # Restore Custom Chart Title
                custom_chart_title = meta.get("custom_chart_title", "")
                self.chart_title_input.setText(custom_chart_title)
            
            # 4. Run regression
            self.calculate_regression()
            self.sidebar_status.setText("已自动恢复您上次异常关闭时的会话数据和计算！")
            return True
        except Exception as e:
            print(f"恢复会话失败: {e}")
            return False

    def on_y_item_changed(self, item):
        if self.fit_results is not None:
            self.calculate_regression()

    def on_header_double_clicked(self, index):
        old_name = self.input_data_table.horizontalHeaderItem(index).text()
        new_name, ok = QInputDialog.getText(
            self, "重命名表头", f"将列 '{old_name}' 重命名为:", QLineEdit.Normal, old_name
        )
        if ok and new_name.strip():
            new_name = new_name.strip()
            # Update table header
            self.input_data_table.horizontalHeaderItem(index).setText(new_name)
            # Sync with current_df if it exists
            if self.current_df is not None:
                cols = list(self.current_df.columns)
                if index < len(cols):
                    old_col_name = cols[index]
                    self.current_df.rename(columns={old_col_name: new_name}, inplace=True)
                    
                    # Update column selectors without losing selections
                    curr_x = self.x_combobox.currentText()
                    if curr_x == old_col_name:
                        curr_x = new_name
                    
                    curr_ys = self.get_selected_y_columns()
                    curr_ys = [new_name if y == old_col_name else y for y in curr_ys]
                    
                    self.x_combobox.blockSignals(True)
                    self.x_combobox.clear()
                    self.x_combobox.addItems(list(self.current_df.columns))
                    self.x_combobox.setCurrentText(curr_x)
                    self.x_combobox.blockSignals(False)
                    
                    self.update_y_list_widget(list(self.current_df.columns), curr_ys)
                    
                    self.sidebar_status.setText(f"列已重命名为: {new_name}")
                    
                    if self.fit_results is not None:
                        self.calculate_regression()

    def on_active_y_changed(self):
        selected_ys = self.get_selected_y_columns()
        active_y = self.active_y_combo.currentText() if self.active_y_combo.count() > 0 else (selected_ys[0] if selected_ys else "")
        if not active_y or not self.fit_results or active_y not in self.fit_results:
            return
            
        x_col = self.x_combobox.currentText()
        res = self.fit_results[active_y]
        
        self.update_metrics_display(x_col, active_y)
        self.draw_regression_plots()
        self.update_stats_table()
        
        self.pred_x_input.setValue(float(np.mean(res['x_data'])))
        self.pred_x_label.setText(f"输入自变量 {x_col} 的值:")
        self.calculate_prediction()

    def calculate_regression(self):
        if self.current_df is None or self.current_df.empty:
            QMessageBox.warning(self, "无数据", "请先解析或载入有效数据。")
            return
            
        x_col = self.x_combobox.currentText()
        selected_ys = self.get_selected_y_columns()
        
        if not selected_ys:
            QMessageBox.warning(self, "未选择因变量", "请在因变量列表中选择至少一个因变量。")
            return
            
        # Auto-save session data for recovery (only if not loading demo data)
        if not getattr(self, 'is_loading_demo', False):
            self.auto_save_session()
        
        model_type = self.model_combobox.currentData()
        
        self.fit_results = {}
        for y_col in selected_ys:
            try:
                res = regression.fit_regression(self.current_df, x_col, y_col, model_type)
                self.fit_results[y_col] = res
            except Exception as e:
                QMessageBox.critical(self, "拟合计算错误", f"在拟合因变量 '{y_col}' 时出错:\n{str(e)}")
                self.fit_results = None
                return
                
        # Populate active Y selector
        prev_active = self.active_y_combo.currentText()
        self.active_y_combo.blockSignals(True)
        self.active_y_combo.clear()
        self.active_y_combo.addItems(selected_ys)
        if prev_active in selected_ys:
            self.active_y_combo.setCurrentText(prev_active)
        else:
            self.active_y_combo.setCurrentIndex(0)
        self.active_y_combo.blockSignals(False)
        
        if len(selected_ys) > 1:
            self.active_y_bar.setVisible(True)
        else:
            self.active_y_bar.setVisible(False)
            
        # Enable action buttons
        self.save_plot_btn.setEnabled(True)
        self.save_resid_plot_btn.setEnabled(True)
        self.export_report_btn.setEnabled(True)
        self.export_data_btn.setEnabled(True)
        self.pred_btn.setEnabled(True)
        
        # Trigger layout update for active Y
        self.on_active_y_changed()
        
        self.sidebar_status.setText(f"回归分析运行完毕！已成功拟合 {len(selected_ys)} 组因变量数据。")

    def update_metrics_display(self, x_col, y_col):
        res = self.fit_results[y_col]
        model_type = res['model_type']
        
        # 1. R-squared (comparable in original scale!)
        r_sq_val = f"{res['r_squared']:.4f}"
        if res['r_squared'] >= 0.8:
            r_sq_desc = "拟合极其优秀"
            r_sq_color = "#10b981" # green
        elif res['r_squared'] >= 0.5:
            r_sq_desc = "中等拟合效果"
            r_sq_color = "#3b82f6" # blue
        else:
            r_sq_desc = "拟合效果较弱"
            r_sq_color = "#ef4444" # red
        self.card_rsq.update_values(r_sq_val, r_sq_desc, r_sq_color)
        
        # 2. Correlation r
        r_val = f"{res['r_value']:.4f}"
        if res['r_value'] > 0:
            corr_desc = f"强正相关 ({res['r_value']:.2f})" if res['r_value'] >= 0.7 else f"中正相关 ({res['r_value']:.2f})"
            corr_color = "#06b6d4" # cyan
        else:
            corr_desc = f"强负相关 ({res['r_value']:.2f})" if res['r_value'] <= -0.7 else f"中负相关 ({res['r_value']:.2f})"
            corr_color = "#ec4899" # pink
        self.card_corr.update_values(r_val, corr_desc, corr_color)
        
        # 3. P-Value
        p_val = res['p_value']
        if p_val < 0.001:
            p_str = "< 0.001"
            p_desc = "极显著 (p < 0.1%)"
            p_color = "#10b981"
        elif p_val < 0.05:
            p_str = f"{p_val:.4f}"
            p_desc = "显著 (p < 5%)"
            p_color = "#10b981"
        else:
            p_str = f"{p_val:.4f}"
            p_desc = "不显著 (p > 5%)"
            p_color = "#ef4444"
        self.card_pval.update_values(p_str, p_desc, p_color)
        
        # 4. Equation formatting
        a = res['a']
        b = res['b']
        
        if model_type == regression.MODEL_LINEAR:
            sign = "+" if b >= 0 else "-"
            eq_str = f"Y = {a:.4f}*X {sign} {abs(b):.4f}"
        elif model_type == regression.MODEL_LOGARITHMIC:
            sign = "+" if b >= 0 else "-"
            eq_str = f"Y = {a:.4f}*ln(X) {sign} {abs(b):.4f}"
        elif model_type == regression.MODEL_EXPONENTIAL:
            eq_str = f"Y = {a:.4f} * e^({b:.4f}*X)"
        elif model_type == regression.MODEL_POWER:
            eq_str = f"Y = {a:.4f} * X^({b:.4f})"
        elif model_type == regression.MODEL_QUADRATIC:
            c = res['c']
            sign_b = "+" if b >= 0 else "-"
            sign_c = "+" if c >= 0 else "-"
            eq_str = f"Y = {a:.4f}*X² {sign_b} {abs(b):.4f}*X {sign_c} {abs(c):.4f}"
        elif model_type == regression.MODEL_SPLINE:
            eq_str = "分段三次样条曲线 (Cubic Spline)"
            
        model_names = {
            regression.MODEL_LINEAR: "线性回归",
            regression.MODEL_LOGARITHMIC: "对数回归",
            regression.MODEL_EXPONENTIAL: "指数回归",
            regression.MODEL_POWER: "幂函数回归",
            regression.MODEL_QUADRATIC: "二次多项式",
            regression.MODEL_SPLINE: "三次样条插值"
        }
        self.card_formula.update_values(eq_str, f"模型: {model_names[model_type]}", "#a78bfa")

    def refresh_preview_plots(self):
        if self.fit_results is not None:
            self.draw_regression_plots()

    def draw_regression_plots(self):
        if not self.fit_results:
            return
            
        x_col = self.x_combobox.currentText()
        selected_ys = self.get_selected_y_columns()
        active_y = self.active_y_combo.currentText() if self.active_y_combo.count() > 0 else (selected_ys[0] if selected_ys else "")
        if not active_y or active_y not in self.fit_results:
            return
            
        # Get active Y results
        res_active = self.fit_results[active_y]
        model_type = res_active['model_type']
        
        # --- Main Regression Plot ---
        ax = self.plot_canvas.axes
        ax.clear()
        
        # Fetch global style settings
        line_style = self.line_style_combo.currentData()
        
        COLORS_PALETTE = [
            ("#a78bfa", "#8b5cf6"),  # Purple (Lavender / Royal)
            ("#3b82f6", "#2563eb"),  # Blue
            ("#10b981", "#059669"),  # Green (Emerald / Forest)
            ("#f43f5e", "#e11d48"),  # Red (Rose / Crimson)
            ("#f97316", "#ea580c"),  # Orange
            ("#06b6d4", "#0891b2"),  # Cyan (Aurora)
            ("#d97706", "#b45309"),  # Amber / Yellow
            ("#ec4899", "#db2777"),  # Pink
        ]
        
        for idx, y_col in enumerate(selected_ys):
            if y_col not in self.fit_results:
                continue
            res = self.fit_results[y_col]
            x = res['x_data']
            y = res['y_data']
            
            # Determine colors
            if len(selected_ys) == 1:
                pt_color = self.pt_color_combo.currentData()
                line_color = self.line_color_combo.currentData()
            else:
                pt_color = COLORS_PALETTE[idx % len(COLORS_PALETTE)][0]
                line_color = COLORS_PALETTE[idx % len(COLORS_PALETTE)][1]
                
            # Plot Scatter data points
            if self.show_pts_chk.isChecked():
                ax.scatter(x, y, color=pt_color, alpha=0.7, edgecolors='#ffffff', linewidths=0.5, s=40, label=f'{y_col} 观测数据', zorder=4)
                
            # Generate dense X grid for smooth confidence bands
            x_min, x_max = np.min(x), np.max(x)
            if model_type in [regression.MODEL_LOGARITHMIC, regression.MODEL_POWER]:
                x_min = max(1e-5, x_min)
                
            x_grid = np.linspace(
                x_min - 0.05 * np.ptp(x) if (x_min - 0.05 * np.ptp(x) > 0 or model_type not in [regression.MODEL_LOGARITHMIC, regression.MODEL_POWER]) else 1e-5,
                x_max + 0.05 * np.ptp(x),
                200
            )
            y_fit, ci_lower, ci_upper, pi_lower, pi_upper = regression.calculate_confidence_bands(res, x_grid)
            
            # Plot Regression Curve
            if self.show_curve_chk.isChecked():
                ax.plot(x_grid, y_fit, color=line_color, linestyle=line_style, linewidth=2.5, label=f'{y_col} 拟合曲线', zorder=5)
                
            # For active Y, draw Confidence and Prediction intervals (only if not spline)
            if y_col == active_y and model_type != regression.MODEL_SPLINE:
                # Fill 95% Confidence Interval band (Mean Response)
                if self.show_ci_chk.isChecked():
                    ax.fill_between(x_grid, ci_lower, ci_upper, color=line_color, alpha=0.15, label=f'{y_col} 95% 置信区间', zorder=2)
                
                # Plot 95% Prediction Interval band (Individual Response)
                if self.show_pi_chk.isChecked():
                    ax.plot(x_grid, pi_lower, color='#e4e4e7', linestyle='--', linewidth=1.0, alpha=0.6, label=f'{y_col} 95% 预测区间', zorder=3)
                    ax.plot(x_grid, pi_upper, color='#e4e4e7', linestyle='--', linewidth=1.0, alpha=0.6, zorder=3)
                    
        # Styling
        model_names = {
            regression.MODEL_LINEAR: "线性拟合",
            regression.MODEL_LOGARITHMIC: "对数拟合",
            regression.MODEL_EXPONENTIAL: "指数拟合",
            regression.MODEL_POWER: "幂函数拟合",
            regression.MODEL_QUADRATIC: "二次拟合",
            regression.MODEL_SPLINE: "样条拟合"
        }
        custom_title = self.chart_title_input.text().strip()
        if custom_title:
            ax.set_title(custom_title, fontsize=11, pad=12, fontweight='bold')
        else:
            title_y_str = ", ".join(selected_ys) if len(selected_ys) <= 3 else f"{len(selected_ys)}组因变量"
            ax.set_title(f"{title_y_str} 随 {x_col} 的{model_names[model_type]}图像", fontsize=11, pad=12, fontweight='bold')
        ax.set_xlabel(x_col, fontsize=10, labelpad=8)
        ax.set_ylabel("数值 (Value)" if len(selected_ys) > 1 else selected_ys[0], fontsize=10, labelpad=8)
        
        if self.show_grid_chk.isChecked():
            ax.grid(True, linestyle='--', alpha=0.5, zorder=1)
        else:
            ax.grid(False)
            
        if self.show_legend_chk.isChecked():
            handles, labels = ax.get_legend_handles_labels()
            if handles:
                ax.legend(facecolor='#202024', edgecolor='#2d2d34', loc='best', fontsize=9)
                
        # Draw Equation Box on preview for the active Y column
        show_eq = self.show_eq_chk.isChecked()
        show_r2 = self.show_r2_chk.isChecked()
        if show_eq or show_r2:
            lines = []
            if show_eq:
                a = res_active['a']
                b = res_active['b']
                if model_type == regression.MODEL_LINEAR:
                    sign = "+" if b >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*X {sign} {abs(b):.4f}"
                elif model_type == regression.MODEL_LOGARITHMIC:
                    sign = "+" if b >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*ln(X) {sign} {abs(b):.4f}"
                elif model_type == regression.MODEL_EXPONENTIAL:
                    eq_str = f"{active_y} = {a:.4f} * e^({b:.4f}*X)"
                elif model_type == regression.MODEL_POWER:
                    eq_str = f"{active_y} = {a:.4f} * X^({b:.4f})"
                elif model_type == regression.MODEL_QUADRATIC:
                    c = res_active['c']
                    sign_b = "+" if b >= 0 else "-"
                    sign_c = "+" if c >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*X² {sign_b} {abs(b):.4f}*X {sign_c} {abs(c):.4f}"
                elif model_type == regression.MODEL_SPLINE:
                    eq_str = f"{active_y} = 三次样条插值"
        if show_eq or show_r2:
            lines = []
            if show_eq:
                a = res_active['a']
                b = res_active['b']
                if model_type == regression.MODEL_LINEAR:
                    sign = "+" if b >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*X {sign} {abs(b):.4f}"
                elif model_type == regression.MODEL_LOGARITHMIC:
                    sign = "+" if b >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*ln(X) {sign} {abs(b):.4f}"
                elif model_type == regression.MODEL_EXPONENTIAL:
                    eq_str = f"{active_y} = {a:.4f} * e^({b:.4f}*X)"
                elif model_type == regression.MODEL_POWER:
                    eq_str = f"{active_y} = {a:.4f} * X^({b:.4f})"
                elif model_type == regression.MODEL_QUADRATIC:
                    c = res_active['c']
                    sign_b = "+" if b >= 0 else "-"
                    sign_c = "+" if c >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*X² {sign_b} {abs(b):.4f}*X {sign_c} {abs(c):.4f}"
                lines.append(eq_str)
            if show_r2:
                lines.append(f"{active_y} R² = {res_active['r_squared']:.4f}")
                
            text_str = "\n".join(lines)
            
            x_pos = 0.05
            ha_val = 'left'
            if res_active.get('r_value', 0) < 0:
                x_pos = 0.95
                ha_val = 'right'
                
            ax.text(x_pos, 0.95, text_str,
                    transform=ax.transAxes, verticalalignment='top', horizontalalignment=ha_val,
                    color='#f4f4f5', fontsize=9, fontweight='bold',
                    bbox=dict(facecolor='#18181b', alpha=0.75, edgecolor='#2d2d34', boxstyle='round,pad=0.5'))
                    
        self.plot_canvas.fig.tight_layout()
        self.plot_canvas.draw()

        
        # --- Residuals Diagnostics Plot (for active Y) ---
        ax_res = self.resid_canvas.axes
        ax_res.clear()
        
        y_fitted = res_active['y_pred']
        residuals = res_active['residuals']
        
        # Scatter of residuals vs fitted values
        ax_res.scatter(y_fitted, residuals, color='#f43f5e', alpha=0.7, edgecolors='#ffffff', linewidths=0.5, s=35, zorder=3)
        
        # Draw line at y=0 (ideal residuals)
        ax_res.axhline(0, color='#ffffff', linestyle='--', linewidth=1.2, alpha=0.8, zorder=2)
        
        # Styling
        ax_res.set_title(f"残差值 vs. 拟合值 ({active_y})", fontsize=11, pad=12, fontweight='bold')
        ax_res.set_xlabel("模型拟合值 (Fitted Values)", fontsize=10, labelpad=8)
        ax_res.set_ylabel("残差值 (Residuals)", fontsize=10, labelpad=8)
        ax_res.grid(True, linestyle='--', alpha=0.5, zorder=1)
        
        # Annotate standard error of residuals
        ax_res.text(0.05, 0.05, f"残差标准差 (S_e): {res_active['s_err']:.4f}", transform=ax_res.transAxes, 
                    color='#f4f4f5', bbox=dict(facecolor='#18181b', alpha=0.8, edgecolor='#2d2d34', boxstyle='round,pad=0.5'))
                    
        self.resid_canvas.fig.tight_layout()
        self.resid_canvas.draw()

    def update_stats_table(self):
        selected_ys = self.get_selected_y_columns()
        active_y = self.active_y_combo.currentText() if self.active_y_combo.count() > 0 else (selected_ys[0] if selected_ys else "")
        if not active_y or not self.fit_results or active_y not in self.fit_results:
            return
        res = self.fit_results[active_y]
        model_type = res['model_type']
        
        if model_type == regression.MODEL_SPLINE:
            self.stats_table.setRowCount(1)
            item_desc = QTableWidgetItem("三次样条插值 (分段函数，不适用全局系数)")
            self.stats_table.setItem(0, 0, item_desc)
            for col in range(1, 5):
                self.stats_table.setItem(0, col, QTableWidgetItem("-"))
        elif model_type != regression.MODEL_QUADRATIC:
            self.stats_table.setRowCount(2)
            
            if model_type == regression.MODEL_LINEAR:
                row0_lbl = "截距 (Constant / b)"
                row1_lbl = "斜率 (Slope / a)"
            elif model_type == regression.MODEL_LOGARITHMIC:
                row0_lbl = "截距 (Constant / b)"
                row1_lbl = "对数系数 (log(X) Coeff / a)"
            elif model_type == regression.MODEL_EXPONENTIAL:
                row0_lbl = "倍数系数 (exp(Intercept) / a)"
                row1_lbl = "指数因子 (Exp Coeff / b)"
            elif model_type == regression.MODEL_POWER:
                row0_lbl = "倍数系数 (exp(Intercept) / a)"
                row1_lbl = "幂次指数 (Power Coeff / b)"
                
            # Row 0 - Intercept a
            self.stats_table.setItem(0, 0, QTableWidgetItem(row0_lbl))
            self.stats_table.setItem(0, 1, QTableWidgetItem(f"{res['a']:.6f}"))
            self.stats_table.setItem(0, 2, QTableWidgetItem(f"{res['se_intercept_trans']:.6f} (变换空间)" if model_type in [regression.MODEL_EXPONENTIAL, regression.MODEL_POWER] else f"{res['se_intercept_trans']:.6f}"))
            self.stats_table.setItem(0, 3, QTableWidgetItem(f"{res['t_intercept_trans']:.4f}"))
            self.stats_table.setItem(0, 4, QTableWidgetItem(f"{res['p_value']:.4e}" if res['p_value'] < 0.001 else f"{res['p_value']:.6f}"))
            
            # Row 1 - Slope b
            self.stats_table.setItem(1, 0, QTableWidgetItem(row1_lbl))
            self.stats_table.setItem(1, 1, QTableWidgetItem(f"{res['b']:.6f}"))
            self.stats_table.setItem(1, 2, QTableWidgetItem(f"{res['se_slope_trans']:.6f}"))
            self.stats_table.setItem(1, 3, QTableWidgetItem(f"{res['t_slope_trans']:.4f}"))
            self.stats_table.setItem(1, 4, QTableWidgetItem(f"{res['p_value']:.4e}" if res['p_value'] < 0.001 else f"{res['p_value']:.6f}"))
        else:
            self.stats_table.setRowCount(3)
            
            # Row 0 - a (X^2 coeff)
            self.stats_table.setItem(0, 0, QTableWidgetItem("二次项系数 (X² / a)"))
            self.stats_table.setItem(0, 1, QTableWidgetItem(f"{res['a']:.6f}"))
            self.stats_table.setItem(0, 2, QTableWidgetItem(f"{res['se_a']:.6f}"))
            self.stats_table.setItem(0, 3, QTableWidgetItem(f"{res['t_a']:.4f}"))
            self.stats_table.setItem(0, 4, QTableWidgetItem(f"{res['p_value_a']:.4e}" if res['p_value_a'] < 0.001 else f"{res['p_value_a']:.6f}"))
            
            # Row 1 - b (X coeff)
            self.stats_table.setItem(1, 0, QTableWidgetItem("一次项系数 (X / b)"))
            self.stats_table.setItem(1, 1, QTableWidgetItem(f"{res['b']:.6f}"))
            self.stats_table.setItem(1, 2, QTableWidgetItem(f"{res['se_b']:.6f}"))
            self.stats_table.setItem(1, 3, QTableWidgetItem(f"{res['t_b']:.4f}"))
            self.stats_table.setItem(1, 4, QTableWidgetItem(f"{res['p_value_b']:.4e}" if res['p_value_b'] < 0.001 else f"{res['p_value_b']:.6f}"))
            
            # Row 2 - c (constant)
            self.stats_table.setItem(2, 0, QTableWidgetItem("常数项 (Constant / c)"))
            self.stats_table.setItem(2, 1, QTableWidgetItem(f"{res['c']:.6f}"))
            self.stats_table.setItem(2, 2, QTableWidgetItem(f"{res['se_c']:.6f}"))
            self.stats_table.setItem(2, 3, QTableWidgetItem(f"{res['t_c']:.4f}"))
            self.stats_table.setItem(2, 4, QTableWidgetItem(f"{res['p_value_c']:.4e}" if res['p_value_c'] < 0.001 else f"{res['p_value_c']:.6f}"))
            
        # Center-align all table text cells and set read-only
        for row in range(self.stats_table.rowCount()):
            for col in range(5):
                item = self.stats_table.item(row, col)
                if item:
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setFlags(item.flags() ^ Qt.ItemIsEditable)

    def update_input_data_table(self):
        if self.current_df is None:
            self.input_data_table.clear()
            self.input_data_table.setRowCount(50)
            self.input_data_table.setColumnCount(2)
            self.input_data_table.setHorizontalHeaderLabels(["X (自变量)", "Y (因变量)"])
            return
            
        self.input_data_table.blockSignals(True)
        
        cols = list(self.current_df.columns)
        self.input_data_table.setColumnCount(len(cols))
        self.input_data_table.setHorizontalHeaderLabels(cols)
        
        rows = len(self.current_df)
        display_rows = max(rows + 10, 50)
        self.input_data_table.setRowCount(display_rows)
        
        for r_idx in range(rows):
            for c_idx, col in enumerate(cols):
                val = self.current_df.iloc[r_idx, c_idx]
                val_str = "" if pd.isna(val) else f"{val}"
                item = QTableWidgetItem(val_str)
                item.setTextAlignment(Qt.AlignCenter)
                self.input_data_table.setItem(r_idx, c_idx, item)
                
        for r_idx in range(rows, display_rows):
            for c_idx in range(len(cols)):
                item = QTableWidgetItem("")
                item.setTextAlignment(Qt.AlignCenter)
                self.input_data_table.setItem(r_idx, c_idx, item)
                
        self.input_data_table.blockSignals(False)

    def on_input_table_cell_changed(self, row, column):
        # Read the table into self.current_df safely
        data = []
        headers = []
        for c in range(self.input_data_table.columnCount()):
            header_item = self.input_data_table.horizontalHeaderItem(c)
            headers.append(header_item.text() if header_item else f"Column_{c}")
        
        for r in range(self.input_data_table.rowCount()):
            row_data = []
            is_empty = True
            for c in range(self.input_data_table.columnCount()):
                item = self.input_data_table.item(r, c)
                val = item.text().strip() if item else ""
                row_data.append(val)
                if val:
                    is_empty = False
            if not is_empty:
                data.append(row_data)
                
        if data:
            df = pd.DataFrame(data, columns=headers)
            for col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            self.current_df = df.dropna(how='all')
        else:
            self.current_df = None
            
        item = self.input_data_table.item(row, column)
        text = item.text().strip() if item else ""
        self.sidebar_status.setText(f"已更新单元格 ({row+1}, {column+1}) 的值为: {text}")
        
        # Enable calculate button and dropdowns if data is valid
        if self.current_df is not None and len(self.current_df) >= 2:
            self.calculate_btn.setEnabled(True)
            self.sync_selectors_with_table()
            self.variables_group.setEnabled(True)
            self.preview_group.setEnabled(True)
        else:
            self.calculate_btn.setEnabled(False)
            
        # If regression fit exists, auto recalculate to sync everything!
        if self.fit_results is not None:
            self.calculate_regression()

    def calculate_prediction(self):
        if not self.fit_results:
            return
            
        selected_ys = self.get_selected_y_columns()
        active_y = self.active_y_combo.currentText() if self.active_y_combo.count() > 0 else (selected_ys[0] if selected_ys else "")
        if not active_y or active_y not in self.fit_results:
            return
            
        x_val = self.pred_x_input.value()
        x_col = self.x_combobox.currentText()
        res = self.fit_results[active_y]
        
        try:
            pred_res = regression.predict_single_value(res, x_val)
            
            # Display pred outcomes in formatted Chinese text
            summary = (
                f"<b>预测结果详情 ({active_y}):</b><br/>"
                f"自变量 <b>{x_col}</b> = <b>{x_val:.4f}</b> 时，"
                f"因变量 <b>{active_y}</b> 的拟合预测值为: <span style='color: #06b6d4; font-size: 16px; font-weight: bold;'>{pred_res['prediction']:.4f}</span><br/><br/>"
                f"• <b>95% 总体均值置信区间 (Confidence Interval):</b><br/>"
                f"  &nbsp;&nbsp;&nbsp;&nbsp;<span style='color: #a78bfa; font-weight: bold;'>[{pred_res['ci'][0]:.4f}, {pred_res['ci'][1]:.4f}]</span><br/>"
                f"  &nbsp;&nbsp;&nbsp;&nbsp;<i>(释义: 代表自变量为该值时，因变量<b>总体平均水平</b>所在的 95% 置信范围)</i><br/><br/>"
                f"• <b>95% 个体观测值预测区间 (Prediction Interval):</b><br/>"
                f"  &nbsp;&nbsp;&nbsp;&nbsp;<span style='color: #f43f5e; font-weight: bold;'>[{pred_res['pi'][0]:.4f}, {pred_res['pi'][1]:.4f}]</span><br/>"
                f"  &nbsp;&nbsp;&nbsp;&nbsp;<i>(释义: 代表该点处<b>单个新样本观测值</b>所在的 95% 置信范围，包含个体随机误差)</i>"
            )
            self.pred_results_lbl.setText(summary)
        except Exception as e:
            self.pred_results_lbl.setText(f"<span style='color: #ef4444; font-weight: bold;'>预测失效: {str(e)}</span>")

    def load_demo_data(self):
        # Demo dataset representing: Study Hours (X) vs Exam Score 1 (Y1) and Exam Score 2 (Y2)
        demo_data = {
            "学习时长": [2.5, 3.0, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0, 7.5, 8.0, 9.0, 9.5, 10.0, 11.0, 12.0],
            "期末成绩": [53.0, 56.0, 64.0, 68.0, 70.0, 75.0, 78.0, 82.0, 86.0, 88.0, 92.0, 94.0, 97.0, 99.0, 100.0],
            "模拟成绩": [48.0, 50.0, 58.0, 61.0, 65.0, 70.0, 72.0, 76.0, 80.0, 82.0, 87.0, 90.0, 92.0, 95.0, 96.0]
        }
        self.current_df = pd.DataFrame(demo_data)
        self.update_input_data_table()
        self.data_tabs.setCurrentIndex(0) # Select table tab
        
        self.parse_data()
        self.update_y_list_widget(list(self.current_df.columns), ["期末成绩", "模拟成绩"])
        
        self.is_loading_demo = True
        self.calculate_regression()
        self.is_loading_demo = False
        
        self.sidebar_status.setText("成功加载『学习时间 vs 期末/模拟成绩』多组示例数据！")

    def clear_all(self):
        self.current_df = None
        self.clear_regression_results()
        
        self.input_data_table.blockSignals(True)
        self.input_data_table.clearContents()
        self.input_data_table.setRowCount(50)
        self.input_data_table.setColumnCount(2)
        self.input_data_table.setHorizontalHeaderLabels(["X (自变量)", "Y (因变量)"])
        self.input_data_table.blockSignals(False)
        
        self.file_path_edit.clear()
        self.x_combobox.clear()
        self.y_list_widget.clear()
        self.chart_title_input.clear()
        self.variables_group.setEnabled(False)
        self.preview_group.setEnabled(False)
        
        # Delete auto-save files
        try:
            if getattr(sys, 'frozen', False):
                app_dir = os.path.dirname(sys.executable)
            else:
                app_dir = os.path.dirname(os.path.abspath(__file__))
            backup_csv = os.path.join(app_dir, "autosave_data.csv")
            backup_json = os.path.join(app_dir, "autosave_meta.json")
            if os.path.exists(backup_csv):
                os.remove(backup_csv)
            if os.path.exists(backup_json):
                os.remove(backup_json)
        except Exception as e:
            print(f"删除自动保存备份失败: {e}")
            
        self.sidebar_status.setText("已清空")

    def save_regression_plot(self):
        if not self.fit_results:
            return
            
        dialog = PlotExportDialog(self)
        if dialog.exec() == QDialog.Accepted:
            settings = dialog.get_settings()
            
            # File Dialog
            file_filter = "PNG 图像 (*.png)"
            if settings['theme'] != 'transparent':
                file_filter += ";;PDF 文档 (*.pdf)"
            file_path, _ = QFileDialog.getSaveFileName(self, "保存自定义回归曲线图像", "regression_fit.png", file_filter)
            
            if file_path:
                try:
                    self.export_custom_plot(file_path, settings)
                    QMessageBox.information(self, "保存成功", f"图表图像已根据自定义设置成功保存至:\n{file_path}")
                except Exception as e:
                    QMessageBox.critical(self, "保存失败", f"无法保存自定义图表:\n{str(e)}")
    def export_custom_plot(self, file_path, settings):
        # Create a temporary Figure and Axis for custom styling during export
        fig = Figure(figsize=(7.5, 5.5), dpi=settings['dpi'])
        ax = fig.add_subplot(111)
        
        theme = settings['theme']
        
        # Configure colors based on the theme
        if theme == 'dark':
            fig.patch.set_facecolor('#202024')
            ax.set_facecolor('#18181b')
            text_color = '#f4f4f5'
            label_color = '#a1a1aa'
            grid_color = '#2d2d34'
            spine_color = '#3f3f46'
            pi_color = '#e4e4e7'
        elif theme == 'light':
            fig.patch.set_facecolor('#ffffff')
            ax.set_facecolor('#ffffff')
            text_color = '#1f2937' # dark gray
            label_color = '#4b5563' # gray
            grid_color = '#e5e7eb' # light gray
            spine_color = '#d1d5db'
            pi_color = '#6b7280'
        else:  # transparent
            fig.patch.set_alpha(0.0)
            ax.patch.set_alpha(0.0)
            text_color = '#1f2937'
            label_color = '#4b5563'
            grid_color = '#e5e7eb'
            spine_color = '#cbd5e1'
            pi_color = '#6b7280'
            
        # Apply spine colors
        for side in ['bottom', 'left', 'top', 'right']:
            ax.spines[side].set_color(spine_color)
            
        ax.tick_params(colors=label_color, which='both')
        if settings['show_ticks']:
            ax.xaxis.label.set_color(label_color)
            ax.yaxis.label.set_color(label_color)
            
        # Get data
        x_col = self.x_combobox.currentText()
        selected_ys = self.get_selected_y_columns()
        active_y = self.active_y_combo.currentText() if self.active_y_combo.count() > 0 else (selected_ys[0] if selected_ys else "")
        if not active_y or active_y not in self.fit_results:
            return
            
        res_active = self.fit_results[active_y]
        model_type = res_active['model_type']
        
        custom_line_style = self.line_style_combo.currentData()
        
        COLORS_PALETTE = [
            ("#a78bfa", "#8b5cf6"),  # Purple
            ("#3b82f6", "#2563eb"),  # Blue
            ("#10b981", "#059669"),  # Green
            ("#f43f5e", "#e11d48"),  # Red
            ("#f97316", "#ea580c"),  # Orange
            ("#06b6d4", "#0891b2"),  # Cyan
            ("#d97706", "#b45309"),  # Amber
            ("#ec4899", "#db2777"),  # Pink
        ]
        
        for idx, y_col in enumerate(selected_ys):
            if y_col not in self.fit_results:
                continue
            res = self.fit_results[y_col]
            x = res['x_data']
            y = res['y_data']
            
            # Determine colors
            if len(selected_ys) == 1:
                pt_color = self.pt_color_combo.currentData()
                line_color = self.line_color_combo.currentData()
            else:
                pt_color = COLORS_PALETTE[idx % len(COLORS_PALETTE)][0]
                line_color = COLORS_PALETTE[idx % len(COLORS_PALETTE)][1]
                
            # Plot Scatter data points
            if settings['show_points']:
                ax.scatter(x, y, color=pt_color, alpha=0.75, 
                           edgecolors='#ffffff' if theme == 'dark' else '#1f2937', 
                           linewidths=0.5, s=40, label=f'{y_col} 实际观测数据', zorder=4)
                           
            # Generate dense X grid for smooth curves
            x_min, x_max = np.min(x), np.max(x)
            if model_type in [regression.MODEL_LOGARITHMIC, regression.MODEL_POWER]:
                x_min = max(1e-5, x_min)
                
            x_grid = np.linspace(
                x_min - 0.05 * np.ptp(x) if (x_min - 0.05 * np.ptp(x) > 0 or model_type not in [regression.MODEL_LOGARITHMIC, regression.MODEL_POWER]) else 1e-5,
                x_max + 0.05 * np.ptp(x),
                200
            )
            y_fit, ci_lower, ci_upper, pi_lower, pi_upper = regression.calculate_confidence_bands(res, x_grid)
            
            # Plot Fitted Curve
            if settings['show_curve']:
                ax.plot(x_grid, y_fit, color=line_color, linestyle=custom_line_style, linewidth=2.5, label=f'{y_col} 拟合曲线', zorder=5)
                
            # CI and PI for active Y
            if y_col == active_y:
                if settings['show_ci']:
                    ax.fill_between(x_grid, ci_lower, ci_upper, color=line_color, alpha=0.18, label=f'{y_col} 95% 置信区间', zorder=2)
                if settings['show_pi']:
                    ax.plot(x_grid, pi_lower, color=pi_color, linestyle='--', linewidth=1.2, alpha=0.7, label=f'{y_col} 95% 预测区间', zorder=3)
                    ax.plot(x_grid, pi_upper, color=pi_color, linestyle='--', linewidth=1.2, alpha=0.7, zorder=3)
                    
        # Grid lines
        if settings['show_grid']:
            ax.grid(True, linestyle='--', color=grid_color, alpha=0.6, zorder=1)
        else:
            ax.grid(False)
            
        # Axis Ticks and Labels
        if settings['show_ticks']:
            ax.set_xlabel(x_col, fontsize=10, labelpad=8)
            ax.set_ylabel("数值 (Value)" if len(selected_ys) > 1 else selected_ys[0], fontsize=10, labelpad=8)
        else:
            # Hide ticks, tick labels, and axes labels
            ax.set_xlabel('')
            ax.set_ylabel('')
            ax.tick_params(bottom=False, left=False, labelbottom=False, labelleft=False)
            
        # Title
        if settings['show_title']:
            custom_title = self.chart_title_input.text().strip()
            if custom_title:
                ax.set_title(custom_title, fontsize=12, pad=12, fontweight='bold', color=text_color)
            else:
                model_names = {
                    regression.MODEL_LINEAR: "线性拟合",
                    regression.MODEL_LOGARITHMIC: "对数拟合",
                    regression.MODEL_EXPONENTIAL: "指数拟合",
                    regression.MODEL_POWER: "幂函数拟合",
                    regression.MODEL_QUADRATIC: "二次拟合",
                    regression.MODEL_SPLINE: "样条拟合"
                }
                title_y_str = ", ".join(selected_ys) if len(selected_ys) <= 3 else f"{len(selected_ys)}组因变量"
                ax.set_title(f"{title_y_str} 随 {x_col} 的{model_names[model_type]}图像", 
                             fontsize=12, pad=12, fontweight='bold', color=text_color)
                         
        # Legend
        if settings['show_legend']:
            handles, labels = ax.get_legend_handles_labels()
            if handles:
                ax.legend(facecolor=fig.patch.get_facecolor() if theme != 'transparent' else '#ffffff', 
                          edgecolor=spine_color, loc='best', fontsize=9,
                          labelcolor=text_color if theme != 'transparent' else '#1f2937')
                          
        # Draw Equation / R2 Box for active Y
        show_eq = settings.get('show_equation', False)
        show_r2 = settings.get('show_r2', False)
        if show_eq or show_r2:
            lines = []
            if show_eq:
                a = res_active['a']
                b = res_active['b']
                if model_type == regression.MODEL_LINEAR:
                    sign = "+" if b >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*X {sign} {abs(b):.4f}"
                elif model_type == regression.MODEL_LOGARITHMIC:
                    sign = "+" if b >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*ln(X) {sign} {abs(b):.4f}"
                elif model_type == regression.MODEL_EXPONENTIAL:
                    eq_str = f"{active_y} = {a:.4f} * e^({b:.4f}*X)"
                elif model_type == regression.MODEL_POWER:
                    eq_str = f"{active_y} = {a:.4f} * X^({b:.4f})"
                elif model_type == regression.MODEL_QUADRATIC:
                    c = res_active['c']
                    sign_b = "+" if b >= 0 else "-"
                    sign_c = "+" if c >= 0 else "-"
                    eq_str = f"{active_y} = {a:.4f}*X² {sign_b} {abs(b):.4f}*X {sign_c} {abs(c):.4f}"
                elif model_type == regression.MODEL_SPLINE:
                    eq_str = f"{active_y} = 三次样条插值"
                lines.append(eq_str)
            if show_r2:
                lines.append(f"{active_y} R² = {res_active['r_squared']:.4f}")
                
            text_str = "\n".join(lines)
            
            x_pos = 0.05
            ha_val = 'left'
            if res_active.get('r_value', 0) < 0:
                x_pos = 0.95
                ha_val = 'right'
                
            ax.text(x_pos, 0.95, text_str,
                    transform=ax.transAxes, verticalalignment='top', horizontalalignment=ha_val,
                    color=text_color if theme != 'transparent' else '#1f2937', 
                    fontsize=10, fontweight='bold',
                    bbox=dict(facecolor=fig.patch.get_facecolor() if theme != 'transparent' else '#ffffff', 
                              alpha=0.75, edgecolor=spine_color, boxstyle='round,pad=0.5'))
                              
        fig.tight_layout()
        
        # Save output
        if theme == 'transparent':
            fig.savefig(file_path, dpi=settings['dpi'], transparent=True)
        else:
            fig.savefig(file_path, dpi=settings['dpi'], facecolor=fig.patch.get_facecolor(), transparent=False)

    def save_residuals_plot(self):
        if self.fit_results is None:
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "保存残差图", "residual_diagnostic.png", "PNG 图像 (*.png)")
        if file_path:
            try:
                self.resid_canvas.fig.savefig(file_path, dpi=300, facecolor='#202024')
                QMessageBox.information(self, "保存成功", f"残差图已成功保存至:\n{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "保存失败", f"无法保存残差图:\n{str(e)}")

    def export_fitted_data(self):
        if not self.fit_results:
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "导出回归拟合结果数据", "fitted_results.csv", "CSV 数据表 (*.csv)")
        if file_path:
            try:
                x_col = self.x_combobox.currentText()
                selected_ys = self.get_selected_y_columns()
                
                # Build export dataframe
                export_dict = {}
                first_y = selected_ys[0]
                export_dict[x_col] = self.fit_results[first_y]['x_data']
                
                for y_col in selected_ys:
                    res = self.fit_results[y_col]
                    export_dict[f"{y_col}_实际值"] = res['y_data']
                    export_dict[f"{y_col}_预测值_Fit"] = res['y_pred']
                    export_dict[f"{y_col}_残差_Residual"] = res['residuals']
                    
                export_df = pd.DataFrame(export_dict)
                export_df.to_csv(file_path, index=False, encoding='utf-8-sig')
                QMessageBox.information(self, "导出成功", f"拟合数据表已成功导出至:\n{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "导出失败", f"无法导出数据表:\n{str(e)}")

    def export_full_report(self):
        if not self.fit_results:
            return
            
        file_path, _ = QFileDialog.getSaveFileName(self, "导出回归分析报告", "regression_report.txt", "文本文件 (*.txt)")
        if file_path:
            try:
                x_col = self.x_combobox.currentText()
                selected_ys = self.get_selected_y_columns()
                
                model_names = {
                    regression.MODEL_LINEAR: "一元线性回归 (Linear)",
                    regression.MODEL_LOGARITHMIC: "对数曲线回归 (Logarithmic)",
                    regression.MODEL_EXPONENTIAL: "指数曲线回归 (Exponential)",
                    regression.MODEL_POWER: "幂函数曲线回归 (Power)",
                    regression.MODEL_QUADRATIC: "二次多项式回归 (Quadratic)",
                    regression.MODEL_SPLINE: "三次样条插值 (Cubic Spline)"
                }
                
                report = (
                    "========================================================================\n"
                    "               多变量曲线回归分析报告 (Regression Analysis Report)         \n"
                    "========================================================================\n"
                    f"自变量 (X): {x_col}\n"
                    f"样本总行数: {len(self.current_df)}\n"
                    f"因变量个数: {len(selected_ys)}\n"
                    "========================================================================\n\n"
                )
                
                for y_col in selected_ys:
                    res = self.fit_results[y_col]
                    model_type = res['model_type']
                    
                    if model_type == regression.MODEL_LINEAR:
                        sign = "+" if res['b'] >= 0 else "-"
                        eq_str = f"Y = {res['a']:.6f} * X {sign} {abs(res['b']):.6f}"
                    elif model_type == regression.MODEL_LOGARITHMIC:
                        sign = "+" if res['b'] >= 0 else "-"
                        eq_str = f"Y = {res['a']:.6f} * ln(X) {sign} {abs(res['b']):.6f}"
                    elif model_type == regression.MODEL_EXPONENTIAL:
                        eq_str = f"Y = {res['a']:.6f} * e^({res['b']:.6f} * X)"
                    elif model_type == regression.MODEL_POWER:
                        eq_str = f"Y = {res['a']:.6f} * X^({res['b']:.6f})"
                    elif model_type == regression.MODEL_QUADRATIC:
                        sign_b = "+" if res['b'] >= 0 else "-"
                        sign_c = "+" if res['c'] >= 0 else "-"
                        eq_str = f"Y = {res['a']:.6f} * X^2 {sign_b} {abs(res['b']):.6f} * X {sign_c} {abs(res['c']):.6f}"
                    elif model_type == regression.MODEL_SPLINE:
                        eq_str = "分段三次样条曲线 (Cubic Spline)"
                        
                    report += (
                        f"【因变量: {y_col}】\n"
                        f"  回归模型: {model_names[model_type]}\n"
                        f"  模型样本数 (n): {res['n']}\n"
                        f"  回归拟合方程: {eq_str}\n\n"
                        "  [回归摘要统计]\n"
                        f"    决定系数 (R²): {res['r_squared']:.6f} (原始数据尺度)\n"
                        f"    调整决定系数 (Adjusted R²): {res['adj_r_squared']:.6f}\n"
                        f"    相关系数 (Pearson r): {res['r_value']:.6f}\n"
                        f"    残差标准差 (Std. Error of Regression): {res['s_err']:.6f}\n"
                        f"    平均绝对误差 (MAE): {res['mae']:.6f}\n"
                        f"    均方误差 (MSE): {res['mse']:.6f}\n"
                        f"    均方重构误差 (RMSE): {res['rmse']:.6f}\n"
                        f"    显著性概率 (p-value): {res['p_value']:.4e}\n\n"
                        "  [回归系数与置信区间]\n"
                    )
                    
                    if model_type == regression.MODEL_SPLINE:
                        report += (
                            "    ----------------------------------------------------------------------\n"
                            "    参数        估计值(Estimate)      95% 置信区间(95% CI)\n"
                            "    ----------------------------------------------------------------------\n"
                            "    分段三次样条曲线，无全局回归系数。各节点平滑连接。\n"
                            "    ----------------------------------------------------------------------\n"
                        )
                    elif model_type != regression.MODEL_QUADRATIC:
                        report += (
                            "    ----------------------------------------------------------------------\n"
                            "    参数        估计值(Estimate)      95% 置信区间(95% CI)\n"
                            "    ----------------------------------------------------------------------\n"
                            f"    系数 a      {res['a']:<20.6f}  [{res['a_ci'][0]:.6f}, {res['a_ci'][1]:.6f}]\n"
                            f"    系数 b      {res['b']:<20.6f}  [{res['b_ci'][0]:.6f}, {res['b_ci'][1]:.6f}]\n"
                            "    ----------------------------------------------------------------------\n"
                        )
                    else:
                        report += (
                            "    ----------------------------------------------------------------------\n"
                            "    参数        估计值(Estimate)      95% 置信区间(95% CI)\n"
                            "    ----------------------------------------------------------------------\n"
                            f"    二次项 a    {res['a']:<20.6f}  [{res['a_ci'][0]:.6f}, {res['a_ci'][1]:.6f}]\n"
                            f"    一次项 b    {res['b']:<20.6f}  [{res['b_ci'][0]:.6f}, {res['b_ci'][1]:.6f}]\n"
                            f"    常数项 c    {res['c']:<20.6f}  [{res['c_ci'][0]:.6f}, {res['c_ci'][1]:.6f}]\n"
                            "    ----------------------------------------------------------------------\n"
                        )
                    report += "\n------------------------------------------------------------------------\n\n"
                    
                report += (
                    "\n========================================================================\n"
                    "  报告生成日期: 2026-06-09 | 多模型曲线回归计算器 App\n"
                    "========================================================================\n"
                )
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(report)
                    
                QMessageBox.information(self, "导出成功", f"回归报告已成功保存至:\n{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "导出失败", f"无法生成报告:\n{str(e)}")


def main():
    app = QApplication(sys.argv)
    
    # Force dark application style for windows dialog borders
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#121214"))
    palette.setColor(QPalette.WindowText, QColor("#ffffff"))
    palette.setColor(QPalette.Base, QColor("#18181b"))
    palette.setColor(QPalette.AlternateBase, QColor("#202024"))
    palette.setColor(QPalette.ToolTipBase, QColor("#ffffff"))
    palette.setColor(QPalette.ToolTipText, QColor("#ffffff"))
    palette.setColor(QPalette.Text, QColor("#ffffff"))
    palette.setColor(QPalette.Button, QColor("#27272a"))
    palette.setColor(QPalette.ButtonText, QColor("#ffffff"))
    palette.setColor(QPalette.BrightText, QColor("#ff0000"))
    palette.setColor(QPalette.Highlight, QColor("#8b5cf6"))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(palette)
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
