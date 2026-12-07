"""Persistent, bounded appearance preferences; no engine settings here."""
from pathlib import Path

# base, gradient end, panel, input, text, muted, accent, accent text, border
THEMES = {
    'Black & White': ('#101114','#25282e','#191c21','#22262d','#f7f8fa','#b9c0ca','#f4f5f7','#14171c','#454b55'),
    'Pure White': ('#f6f8fb','#dce5ef','#ffffff','#edf1f6','#142235','#46566a','#1c344c','#ffffff','#a5b3c4'),
    'Ocean Blue': ('#082c43','#167d91','#103a50','#194a60','#f4fbff','#c2dfe8','#91e5ef','#092e40','#558ba0'),
    'Dark Ocean': ('#061824','#0d4153','#102b38','#173c4a','#f1fbff','#bdd6df','#8ed9e8','#082934','#456b7a'),
    'Midnight': ('#101324','#332953','#22243c','#30334e','#f7f5ff','#c7c5dc','#d3c8ff','#221b3c','#5a5b78'),
    'Gray Glass': ('#222830','#596572','#303942','#414b56','#f6f8fa','#d1d9e0','#e0e9f0','#202832','#71808e'),
}
DEFAULT = dict(theme='Black & White', background=False, blur=12, brightness=55, transparency=12)
MAX_IMAGE_BYTES=32*1024*1024
MAX_IMAGE_PIXELS=32_000_000


def normalize(value):
    result=DEFAULT.copy()
    if not isinstance(value,dict): return result
    if isinstance(value.get('theme'),str) and value['theme'] in THEMES: result['theme']=value['theme']
    if type(value.get('background')) is bool: result['background']=value['background']
    for key,limit in [('blur',30),('brightness',100),('transparency',30)]:
        v=value.get(key)
        if type(v) is int: result[key]=max(0,min(limit,v))
    return result


def background_path(root):
    return Path(root)/'appearance'/'background.png'


def rgba(hexcolor, alpha):
    r,g,b=(int(hexcolor[i:i+2],16) for i in (1,3,5))
    return f'rgba({r},{g},{b},{alpha})'


def stylesheet(prefs):
    p=normalize(prefs)
    base,end,panel,field,fg,muted,accent,ink,border=THEMES[p['theme']]
    glass=rgba(panel,round(255*(1-p['transparency']/100)))
    return f'''
    QWidget {{ color:{fg}; font-size:13px; font-family:"Segoe UI","Helvetica Neue",sans-serif; }}
    QMainWindow, QDialog, QMenu, QComboBox QAbstractItemView {{ background:{base}; }}
    QToolTip {{ background:{panel}; color:{fg}; border:1px solid {border}; padding:6px; }}
    QLabel {{ background:transparent; }}
    QLabel#brand {{ font-size:24px;font-weight:800;letter-spacing:1px; }}
    QLabel#heading {{ font-size:26px;font-weight:700; }}
    QLabel#section {{ font-size:17px;font-weight:600; }}
    QLabel#heroTitle {{ font-size:36px;font-weight:800;color:white; }}
    QLabel#heroMeta {{ color:#e3e9ef; }}
    QLabel#muted {{ color:{muted}; }}
    QFrame#panel, QFrame#toolbar, QFrame#appearancePreview {{ background:{glass}; border:1px solid {border};border-radius:16px; }}
    QFrame#hero {{ background:transparent;border:0; }}
    QStackedWidget, QScrollArea, QWidget#page {{ background:transparent;border:0; }}
    QPushButton {{ background:{field};border:1px solid {border};border-radius:12px;padding:9px 14px;font-weight:600; }}
    QPushButton:hover {{ border:1px solid {accent}; }}
    QPushButton:disabled {{ color:{muted};background:{panel}; }}
    QPushButton#primary,QPushButton:checked {{ background:{accent};color:{ink};border:1px solid {accent}; }}
    QLineEdit,QComboBox,QPlainTextEdit,QListWidget {{ background:{field};border:1px solid {border};border-radius:10px;padding:7px;selection-background-color:{accent};selection-color:{ink}; }}
    QListWidget#gameCards {{ background:transparent;border:0;padding:0; }}
    QListWidget::item {{ background:{glass};border:1px solid {border};padding:6px;border-radius:12px; }}
    QListWidget::item:selected {{ background:{field};color:{fg};border:2px solid {accent}; }}
    QProgressBar {{ background:{field};border:0;border-radius:5px; }}
    QProgressBar::chunk {{ background:{accent};border-radius:5px; }}
    QSlider::groove:horizontal {{ height:6px;background:{field};border:1px solid {border};border-radius:3px; }}
    QSlider::handle:horizontal {{ width:16px;margin:-6px 0;background:{accent};border-radius:8px; }}
    QCheckBox {{ spacing:8px; }}
    QSplitter::handle {{ background:transparent; }}
    QScrollBar:vertical {{ width:10px;background:transparent; }}
    QScrollBar::handle:vertical {{ background:{border};min-height:24px;border-radius:5px; }}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{ height:0; }}
    '''
