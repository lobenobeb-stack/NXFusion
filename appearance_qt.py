"""Qt-only wallpaper handling. Wallpaper copies remain local and bounded."""
import os
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QImage, QImageReader, QPainter, QColor, QLinearGradient, QPainterPath
from PySide6.QtWidgets import QWidget
from appearance import THEMES, normalize, background_path, MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS


def read_image(path):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_IMAGE_BYTES:
        raise ValueError('Choose a PNG, JPEG or WebP image under 32 MB.')
    reader=QImageReader(str(path)); reader.setDecideFormatFromContent(True); reader.setAutoTransform(True)
    size=reader.size()
    if bytes(reader.format()).lower() not in (b'png',b'jpeg',b'jpg',b'webp') or not size.isValid() or size.width()*size.height()>MAX_IMAGE_PIXELS:
        raise ValueError('Choose a valid PNG, JPEG or WebP image up to 32 megapixels.')
    if max(size.width(),size.height())>2560:
        size.scale(2560,2560,Qt.KeepAspectRatio); reader.setScaledSize(size)
    image=reader.read()
    if image.isNull(): raise ValueError('Cannot read this background image.')
    return image.convertToFormat(QImage.Format_RGB32)


def import_background(root,source):
    image=read_image(source); target=background_path(root); target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(suffix='.png',dir=target.parent);os.close(fd)
    try:
        if not image.save(name,'PNG'): raise OSError('Cannot save background image.')
        os.replace(name,target)
    finally:
        if os.path.exists(name): os.unlink(name)
    return target


class Backdrop(QWidget):
    def __init__(self,root,parent=None):
        super().__init__(parent);self.root=Path(root); self.prefs=normalize(None); self.original=QImage(); self.soft=QImage(); self._source=None; self._blur=None
    def set_appearance(self,prefs,reload=False):
        self.prefs=normalize(prefs); path=background_path(self.root)
        wanted=str(path) if self.prefs['background'] else None
        if reload or wanted!=self._source:
            self.original=QImage();self._source=wanted;self._blur=None
            if wanted:
                try:self.original=read_image(path)
                except (OSError,ValueError):pass
        blur=self.prefs['blur']
        if self._blur!=blur:
            self.soft=self.original
            if blur and not self.original.isNull():
                # Smooth reduction and enlargement soften the background; cached per value.
                factor=1+blur*1.8
                self.soft=self.original.scaled(max(1,int(self.original.width()/factor)),max(1,int(self.original.height()/factor)),Qt.KeepAspectRatio,Qt.SmoothTransformation)
            self._blur=blur
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.SmoothPixmapTransform)
        base,end,*_=THEMES[self.prefs['theme']]
        g=QLinearGradient(0,0,self.width(),self.height());g.setColorAt(0,QColor(base));g.setColorAt(1,QColor(end));p.fillRect(self.rect(),g)
        if not self.soft.isNull() and self.width()>0 and self.height()>0:
            image=self.soft;scale=max(self.width()/image.width(),self.height()/image.height());w=image.width()*scale;h=image.height()*scale
            p.drawImage(QRectF((self.width()-w)/2,(self.height()-h)/2,w,h),image)
            veil=QColor(base);veil.setAlpha(255-round(self.prefs['brightness']*1.02));p.fillRect(self.rect(),veil)
        p.end()
