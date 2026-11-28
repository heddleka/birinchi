"""Dark 'nebula' Qt stylesheet for BIRINCHI."""

NEBULA_QSS = """
QWidget { background: #050B18; color: #D6EAF5; font-family: 'Inter', 'Segoe UI', sans-serif; }
QMainWindow { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
    stop:0 #040813, stop:0.55 #071225, stop:1 #030711); }
#panel { background: rgba(9, 22, 42, 0.82); border: 1px solid #15334F;
         border-radius: 16px; }
#panel_alt { background: rgba(11, 28, 52, 0.65); border: 1px solid #123049;
             border-radius: 12px; }
#brand { color: #EAFBFF; font-size: 30px; font-weight: 700; letter-spacing: 8px; }
#tagline { color: #5E9AB8; font-size: 10px; letter-spacing: 4px; font-weight: 600; }
#heading { color: #E8F8FF; font-size: 14px; font-weight: 700; letter-spacing: 2px; }
#subtle { color: #678CA5; font-size: 11px; }
#status_pill { background: rgba(0, 210, 255, 0.09); border: 1px solid #1B6A82;
               border-radius: 14px; padding: 5px 14px; color: #7DE7FF; font-size: 11px;
               letter-spacing: 2px; font-weight: 700; }
#status_pill[paused="true"] { color: #FFC978; border-color: #8A6224; }
#status_pill[active="true"] { color: #9DFFE6; border-color: #2E8878; }
QLabel { background: transparent; }
QPushButton { background: rgba(16, 44, 70, 0.75); color: #BEE8F7; border: 1px solid #21506E;
              border-radius: 9px; padding: 7px 14px; font-size: 11px; font-weight: 700;
              letter-spacing: 1px; }
QPushButton:hover { background: rgba(21, 72, 105, 0.9); border-color: #2FC7E8; color: #FFFFFF; }
QPushButton:pressed { background: #155A7B; }
QPushButton#primary { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #0C6C8E, stop:1 #12A9C9); border: 1px solid #35D9F2; color: #F2FEFF; }
QPushButton#danger { border-color: #8A4046; color: #FFB5B5; }
QLineEdit { background: rgba(7, 20, 38, 0.9); border: 1px solid #1A405C; border-radius: 10px;
            padding: 9px 12px; color: #E4F7FF; font-size: 12px; selection-background-color: #12647F; }
QLineEdit:focus { border-color: #2AC4E8; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 6px; margin: 0; }
QScrollBar::handle:vertical { background: #1C4B67; border-radius: 3px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
#bubble_user { background: rgba(15, 66, 98, 0.75); border: 1px solid #236B8F;
               border-radius: 12px; padding: 8px; }
#bubble_assistant { background: rgba(10, 33, 58, 0.9); border: 1px solid #194763;
                    border-radius: 12px; padding: 8px; }
#bubble_system { background: rgba(45, 36, 12, 0.6); border: 1px solid #6B5423;
                 border-radius: 12px; padding: 8px; color: #FFD79A; }
#metric_value { color: #7DE7FF; font-size: 18px; font-weight: 700; }
#metric_title { color: #6E92A8; font-size: 9px; letter-spacing: 2px; font-weight: 700; }
QProgressBar { background: #0B2239; border: 1px solid #163B56; border-radius: 5px;
               height: 8px; text-align: right; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #0D7FA2, stop:1 #3EE3F5); border-radius: 4px; }
QDialog { background: #071225; }
QCheckBox, QRadioButton { color: #CDE7F5; spacing: 8px; }
QSpinBox, QDoubleSpinBox { background: #0A1D33; border: 1px solid #1C4765; border-radius: 6px;
                          padding: 5px; color: #E4F7FF; }
QToolTip { background: #0B2338; border: 1px solid #22617F; color: #D8F4FF; padding: 4px; }
"""
