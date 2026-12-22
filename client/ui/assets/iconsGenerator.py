
from pathlib import Path

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QSize, QRect
from PyQt6.QtGui import QPainter
from PyQt6.QtSvg import QSvgGenerator

import qtawesome as qta


# QtAwesome icon names and their output filenames
ICONS = {
    'pen': 'fa6s.pen', 
    'eye': 'fa6.eye', 
    'eye-slash': 'fa6.eye-slash', 
    'request': 'fa6s.paper-plane', 
    'trash': 'fa6s.trash-can', 
    'archive': 'fa6s.box-archive', 
    'play': 'fa6s.play', 
    'reject': 'fa5s.times', 
    'stop': 'fa6s.stop', 
    'pause': 'fa6s.pause', 
    'plug-circle-exclamation': 'fa6s.plug-circle-exclamation', 
    'undo': 'fa5s.undo', 
    'check': 'fa6s.check', 
    'user': 'fa6s.user', 
    'account-hard-hat': 'mdi6.account-hard-hat', 
    'user-tie': 'fa6s.user-tie', 
    'lock': 'fa6s.lock', 
    'unlock': 'fa6s.unlock', 
    'unlock-keyhole': 'fa6s.unlock-keyhole', 
    'lock-open': 'fa6s.lock-open', 
    'link': 'mdi.link-variant', 

    'home': 'fa5s.home', 
    'people-group': 'fa6s.people-group', 
    'gas-pump': 'fa6s.gas-pump', 
    'clock': 'fa6.clock', 
    'hourglass-half': 'fa5s.hourglass-half', 
    'settings': 'fa6s.gear', 
    'refresh': 'fa6s.rotate-right', 
    'users-gear': 'fa6s.users-gear', 
    'exclamation-triangle': 'fa5s.exclamation-triangle', 
    'shield-check-outline': 'mdi.shield-check-outline', 
    'under-review': 'fa6s.magnifying-glass-chart', 
    'clipboard-check': 'fa6s.clipboard-check', 
    'hourglass': 'fa6.hourglass', 
    'magnifying-glass': 'fa6s.magnifying-glass', 
    'lock-open-variant-outline': 'mdi6.lock-open-variant-outline', 
    'flask': 'fa6s.flask', 
    'lock-open': 'fa6s.lock-open', 
    'tags': 'fa6s.tags', 
    'file-lines': 'fa6s.file-lines', 
    'database': 'fa6s.database', 
    
    'circle-info': 'fa6s.circle-info', 
    'circle-question': 'fa6s.circle-question', 

    'plus': 'fa6s.plus', 
    'keyboard': 'fa6s.keyboard', 
    'excel': 'fa6s.file-excel', 
    'download': 'fa6s.download', 
    'print': 'fa6s.print', 

    'moon': 'fa6s.moon', 
    'sun': 'fa6s.sun', 
    'desktop': 'fa6s.desktop', 
    'palette': 'fa6s.palette', 
    'logout': 'fa6s.arrow-right-from-bracket', 
    'login': 'fa6s.arrow-right-to-bracket', 
    'language': 'fa5s.language', 

    'file-document-outline': 'mdi6.file-document-outline', 
    'wrench': 'fa6s.wrench', 
    'alert-octagon-outline': 'mdi.alert-octagon-outline', 
    'shield-halved': 'fa6s.shield-halved', 
    'rectangle-list': 'fa6.rectangle-list', 
    'paperclip': 'fa6s.paperclip', 
    'pipe': 'mdi6.pipe', 
    'shield-check': 'mdi6.shield-check', 
    'bookmark': 'fa6s.bookmark',

    'arrow-right': 'fa6s.chevron-right',
    'arrow-left': 'fa6s.chevron-left',
    'arrow-down': 'fa6s.chevron-down', 
    'cancel': 'fa6s.xmark',
    'floppy-disk': 'fa6s.floppy-disk',
    'filter': 'fa6s.filter', 
    'unlink': 'mdi.link-variant-off', 
    'history': 'fa6s.clock-rotate-left', 
    'user-check': 'fa6s.user-check', 
    'user-slash': 'fa6s.user-slash',
    'key': 'fa6s.key', 
    
    'zoom-in': 'fa6s.magnifying-glass-plus',
    'zoom-out': 'fa6s.magnifying-glass-minus',
    'fit-width': 'fa6s.left-right',
    'fit-page': 'fa6s.expand',
    'external-link': 'fa6s.arrow-up-right-from-square',
    'file-pdf': 'fa6s.file-pdf',
    'page-single': 'fa6s.file',
    'page-facing': 'fa6s.book-open',
    'page-all': 'fa6s.table-cells-large',
    'save-all': 'mdi6.content-save-all', 
    'printer': 'mdi6.printer', 

    'rotate-left': 'fa6s.rotate-left',
    'rotate-right': 'fa6s.rotate-right',
}

COLORS = {
    "light": "#222020",
    "dark": "#DEDCDC",
}

OUTPUT_DIR = Path(__file__).resolve().parent / "icons"
ICON_SIZE = 64


def export_icon(icon_name, filename, color):
    output = filename.parent / f"{filename.stem}.svg"

    generator = QSvgGenerator()
    generator.setFileName(str(output))
    generator.setSize(QSize(ICON_SIZE, ICON_SIZE))
    generator.setViewBox(QRect(0, 0, ICON_SIZE, ICON_SIZE))

    icon = qta.icon(icon_name, color=color)

    painter = QPainter(generator)
    icon.paint(painter, QRect(0, 0, ICON_SIZE, ICON_SIZE))
    painter.end()

    print(f"Exported: {output}")


def main():
    app = QApplication([])

    for theme, color_code in COLORS.items():
        folder = OUTPUT_DIR / theme
        folder.mkdir(parents=True, exist_ok=True)

        for filename, icon_name in ICONS.items():
            export_icon(
                icon_name,
                folder / f"{filename}.svg",
                color_code
            )

    print("All icons exported successfully!")


if __name__ == "__main__":
    main()
