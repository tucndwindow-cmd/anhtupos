APP_STYLE = r"""
* {
    font-family: "Segoe UI";
    font-size: 13px;
    outline: none;
}
QMainWindow, QWidget {
    background: #F5F7FB;
    color: #172033;
}
QWidget:disabled { color: #7B879B; }
QToolTip {
    background: #172033;
    color: #FFFFFF;
    border: 1px solid #172033;
    border-radius: 7px;
    padding: 7px 10px;
}

/* Typography */
QLabel#title, QLabel#pageTitle {
    color: #111827;
    font-size: 24px;
    font-weight: 800;
}
QLabel#subtitle, QLabel#pageSubtitle, QLabel#muted, QLabel#hint {
    color: #667085;
    font-size: 13px;
    font-weight: 500;
}
QLabel#sectionTitle {
    color: #111827;
    font-size: 16px;
    font-weight: 800;
}

/* Commercial cards and surfaces */
QFrame#card, QFrame#panel, QFrame#searchPanel, QFrame#cartPanel,
QFrame#summaryStrip, QFrame#contentCard, QFrame#filterCard,
QFrame#toolbarCard, QFrame#statCard {
    background: #FFFFFF;
    border: 1px solid #E3E8F0;
    border-radius: 14px;
}
QFrame#softCard {
    background: #F8FAFD;
    border: 1px solid #E7EBF2;
    border-radius: 12px;
}

/* Form controls */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTextEdit {
    background: #FFFFFF;
    color: #172033;
    border: 1px solid #CDD5E1;
    border-radius: 9px;
    padding: 8px 11px;
    min-height: 22px;
    selection-background-color: #2563EB;
    selection-color: #FFFFFF;
}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover,
QDateEdit:hover, QTextEdit:hover { border-color: #98A2B3; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QDateEdit:focus, QTextEdit:focus { border: 1px solid #2563EB; }
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled,
QDoubleSpinBox:disabled, QDateEdit:disabled, QTextEdit:disabled {
    background: #F2F4F7;
    color: #7B879B;
    border-color: #E1E6ED;
}
QLineEdit::placeholder { color: #98A2B3; }
QComboBox { padding-right: 40px; }
QComboBox::drop-down {
    border-left: 1px solid #E2E8F0;
    width: 34px;
    subcontrol-origin: padding;
    subcontrol-position: top right;
}
QComboBox::down-arrow { width: 14px; height: 14px; }
QSpinBox, QDoubleSpinBox { padding-right: 28px; }
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button { width: 22px; }

/* Unified buttons */
QPushButton {
    background: #2563EB;
    color: #FFFFFF;
    border: 1px solid #2563EB;
    border-radius: 9px;
    padding: 8px 14px;
    min-height: 20px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton:hover { background: #1D4ED8; border-color: #1D4ED8; }
QPushButton:pressed { background: #1E40AF; border-color: #1E40AF; }
QPushButton:disabled {
    background: #E4E7EC;
    color: #7B879B;
    border-color: #D0D5DD;
}
QPushButton#secondary, QPushButton#neutral {
    background: #FFFFFF;
    color: #344054;
    border: 1px solid #CDD5E1;
}
QPushButton#secondary:hover, QPushButton#neutral:hover {
    background: #F8FAFC;
    color: #1D2939;
    border-color: #98A2B3;
}
QPushButton#danger {
    background: #FFF1F1;
    color: #C62828;
    border: 1px solid #F5B7B7;
}
QPushButton#danger:hover { background: #FFE2E2; color: #B42318; border-color: #EA9A9A; }
QPushButton#dangerPrimary {
    background: #D92D20;
    color: #FFFFFF;
    border: 1px solid #D92D20;
}
QPushButton#dangerPrimary:hover { background: #B42318; border-color: #B42318; }
QPushButton#success {
    background: #079455;
    color: #FFFFFF;
    border: 1px solid #079455;
}
QPushButton#success:hover { background: #067647; border-color: #067647; }
QPushButton#warning {
    background: #FFF7E6;
    color: #B54708;
    border: 1px solid #FEDF89;
}
QPushButton#warning:hover { background: #FEF0C7; border-color: #FEC84B; }
QPushButton#link {
    background: transparent;
    color: #175CD3;
    border: none;
    padding: 6px 8px;
}
QPushButton#link:hover { background: #EFF6FF; color: #1849A9; }

/* Tables */
QTableWidget {
    background: #FFFFFF;
    alternate-background-color: #FAFBFC;
    color: #172033;
    border: 1px solid #E3E8F0;
    border-radius: 12px;
    gridline-color: #EDF0F4;
    selection-background-color: #E8F1FF;
    selection-color: #172033;
    font-size: 13px;
}
QTableWidget::item { padding: 6px 9px; border: none; }
QTableWidget::item:hover { background: #F3F7FD; }
QTableWidget::item:selected { background: #E8F1FF; color: #172033; }
QHeaderView::section {
    background: #F7F9FC;
    color: #344054;
    padding: 10px;
    border: none;
    border-bottom: 1px solid #E3E8F0;
    font-size: 13px;
    font-weight: 800;
}
QTableCornerButton::section { background: #F7F9FC; border: none; }

/* Tabs and groups */
QTabWidget::pane { border: 1px solid #E3E8F0; border-radius: 10px; background: #FFFFFF; }
QTabBar::tab {
    background: transparent; color: #667085; padding: 9px 14px;
    border-bottom: 2px solid transparent; font-weight: 700;
}
QTabBar::tab:selected { color: #175CD3; border-bottom-color: #2563EB; }
QGroupBox {
    color: #344054; font-weight: 800; border: 1px solid #E3E8F0;
    border-radius: 12px; margin-top: 12px; padding-top: 12px; background: #FFFFFF;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }

/* Scrollbars */
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #C8D0DC; min-height: 34px; border-radius: 5px; }
QScrollBar::handle:vertical:hover { background: #98A2B3; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #C8D0DC; min-width: 34px; border-radius: 5px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* Dialogs and message boxes */
QDialog, QMessageBox { background: #F7F9FC; color: #172033; }
QDialog QLabel, QMessageBox QLabel { color: #172033; font-size: 14px; font-weight: 600; }
QDialog QPushButton, QDialog QDialogButtonBox QPushButton, QMessageBox QPushButton {
    min-width: 96px; min-height: 22px;
}

/* Status and separators */
QFrame[frameShape="4"], QFrame[frameShape="5"] { color: #E3E8F0; }
QProgressBar {
    background: #EAECF0; border: none; border-radius: 6px;
    text-align: center; color: #344054; min-height: 12px;
}
QProgressBar::chunk { background: #2563EB; border-radius: 6px; }


/* Module 68 - interaction, accessibility and visual consistency */
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus, QTableWidget:focus {
    border: 2px solid #2563EB;
}
QCheckBox, QRadioButton {
    color: #344054;
    spacing: 8px;
    min-height: 28px;
    font-weight: 600;
}
QCheckBox::indicator, QRadioButton::indicator {
    width: 18px;
    height: 18px;
}
QCheckBox::indicator:unchecked {
    background: #FFFFFF;
    border: 1px solid #98A2B3;
    border-radius: 5px;
}
QCheckBox::indicator:checked {
    background: #2563EB;
    border: 1px solid #2563EB;
    border-radius: 5px;
}
QRadioButton::indicator:unchecked {
    background: #FFFFFF;
    border: 1px solid #98A2B3;
    border-radius: 9px;
}
QRadioButton::indicator:checked {
    background: #2563EB;
    border: 4px solid #DBEAFE;
    border-radius: 9px;
}
QMenu {
    background: #FFFFFF;
    color: #172033;
    border: 1px solid #D0D5DD;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 8px 18px;
    border-radius: 7px;
}
QMenu::item:selected {
    background: #EFF6FF;
    color: #175CD3;
}
QMenu::separator {
    height: 1px;
    background: #EAECF0;
    margin: 5px 8px;
}
QListWidget, QTreeWidget {
    background: #FFFFFF;
    color: #172033;
    border: 1px solid #E3E8F0;
    border-radius: 10px;
    padding: 4px;
}
QListWidget::item, QTreeWidget::item {
    min-height: 32px;
    padding: 4px 8px;
    border-radius: 6px;
}
QListWidget::item:selected, QTreeWidget::item:selected {
    background: #E8F1FF;
    color: #172033;
}
QStatusBar {
    background: #FFFFFF;
    color: #667085;
    border-top: 1px solid #E3E8F0;
}
QSplitter::handle {
    background: #E7EBF2;
}
QSplitter::handle:hover {
    background: #BFDBFE;
}
QFrame#actionCell, QWidget#actionCell {
    background: transparent;
    border: none;
}
"""

# Module 69 uses the global APP_STYLE above; styles are appended here for clarity.
APP_STYLE += r"""
/* Module 69 - commercial shell, status feedback and productivity */
QStatusBar#commercialStatusBar {
    background: #FFFFFF;
    color: #475467;
    border-top: 1px solid #E3E8F0;
    min-height: 30px;
    padding: 0 10px;
}
QStatusBar#commercialStatusBar::item { border: none; }
QStatusBar QLabel {
    background: transparent;
    color: #475467;
    font-size: 12px;
    font-weight: 600;
    padding: 0 7px;
}
QStatusBar QLabel#statusPage {
    color: #175CD3;
    font-weight: 800;
}
QStatusBar QLabel#statusUser {
    color: #344054;
    font-weight: 700;
}
"""

# Module 83 - final commercial visual polish
APP_STYLE += r"""
/* Module 83 - unified spacing, typography and high-DPI readability */
QWidget { font-size: 13px; }
QLabel { background: transparent; }
QLabel#pageTitle, QLabel#title { font-size: 25px; font-weight: 900; color: #101828; }
QLabel#sectionTitle { font-size: 16px; font-weight: 850; color: #1D2939; }
QLabel#pageSubtitle, QLabel#subtitle, QLabel#muted, QLabel#hint {
    color: #667085; font-size: 13px; font-weight: 550;
}
QFrame#contentCard, QFrame#filterCard, QFrame#toolbarCard, QFrame#statCard,
QFrame#card, QFrame#panel, QFrame#searchPanel, QFrame#cartPanel {
    background: #FFFFFF; border: 1px solid #E4E7EC; border-radius: 14px;
}
QPushButton { min-height: 38px; padding: 0 15px; border-radius: 9px; }
QPushButton#compactAction { min-height: 34px; max-height: 34px; padding: 0 12px; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    min-height: 38px; padding-top: 0; padding-bottom: 0;
}
QTextEdit { padding: 10px 11px; }
QTableWidget { border-radius: 11px; }
QTableWidget::item { padding-left: 10px; padding-right: 10px; }
QHeaderView::section { min-height: 42px; padding: 0 10px; }
QTableWidget QAbstractButton { margin: 0; }
QTabBar::tab { min-height: 36px; padding: 0 16px; }
QGroupBox { padding: 16px 12px 12px 12px; }
QMessageBox { min-width: 430px; }
QMessageBox QLabel { min-width: 320px; }
QToolTip { font-size: 12px; font-weight: 600; }
"""

# Module 132 - Premium feedback components
APP_STYLE += r"""
QFrame#premiumToast {
    background: #FFFFFF;
    border: 1px solid #DCE3EC;
    border-radius: 14px;
    min-width: 330px;
}
QFrame#premiumToast[kind="success"] { border-left: 4px solid #079455; }
QFrame#premiumToast[kind="warning"] { border-left: 4px solid #F79009; }
QFrame#premiumToast[kind="error"] { border-left: 4px solid #D92D20; }
QFrame#premiumToast[kind="info"] { border-left: 4px solid #2563EB; }
QFrame#premiumToast QLabel#toastIcon {
    background: #EFF6FF; color: #175CD3; border-radius: 14px;
    font-size: 16px; font-weight: 900;
}
QFrame#premiumToast[kind="success"] QLabel#toastIcon { background:#ECFDF3; color:#067647; }
QFrame#premiumToast[kind="warning"] QLabel#toastIcon { background:#FFFAEB; color:#B54708; }
QFrame#premiumToast[kind="error"] QLabel#toastIcon { background:#FEF3F2; color:#B42318; }
QFrame#premiumToast QLabel#toastTitle { color:#101828; font-size:13px; font-weight:800; }
QFrame#premiumToast QLabel#toastBody { color:#475467; font-size:12px; font-weight:500; }
QFrame#premiumToast QPushButton#toastClose {
    background:transparent; color:#667085; border:none; padding:0;
    min-width:28px; min-height:28px; font-size:18px;
}
QFrame#premiumToast QPushButton#toastClose:hover { background:#F2F4F7; color:#344054; }

QDialog#premiumConfirmDialog { background:#FFFFFF; }
QDialog#premiumConfirmDialog QLabel#confirmTitle { color:#101828; font-size:18px; font-weight:800; }
QDialog#premiumConfirmDialog QLabel#confirmBody { color:#475467; font-size:14px; font-weight:500; }

QFrame#loadingOverlay { background: rgba(15, 23, 42, 105); }
QFrame#loadingOverlay QFrame#loadingCard {
    background:#FFFFFF; border:1px solid #E4E7EC; border-radius:16px;
}
QFrame#loadingOverlay QLabel#loadingSpinner { color:#2563EB; font-size:26px; font-weight:900; }
QFrame#loadingOverlay QLabel#loadingText { color:#1D2939; font-size:14px; font-weight:700; }
"""
