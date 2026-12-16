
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
    'paper-plane': 'fa6s.paper-plane', 
    'trash-can': 'fa6s.trash-can', 
    'box-archive': 'fa6s.box-archive', 
    'play': 'fa6s.play', 
    'play': 'fa6s.play', 
    'times': 'fa5s.times', 
    'stop': 'fa6s.stop', 
    'stop': 'fa6s.stop', 
    'times': 'fa5s.times', 
    'pause': 'fa6s.pause', 
    'pause': 'fa6s.pause', 
    'plug-circle-exclamation': 'fa6s.plug-circle-exclamation', 
    'plug-circle-exclamation': 'fa6s.plug-circle-exclamation', 
    'times': 'fa5s.times', 
    'undo': 'fa5s.undo', 
    'check': 'fa6s.check', 
    'file-excel': 'fa6s.file-excel', 
    'print': 'fa6s.print', 
    'gas-pump': 'fa6s.gas-pump', 
    'user': 'fa6s.user', 
    'account-hard-hat': 'mdi6.account-hard-hat', 
    'user-tie': 'fa6s.user-tie', 
    'lock': 'fa6s.lock', 
    'unlock': 'fa6s.unlock', 
    'unlock-keyhole': 'fa6s.unlock-keyhole', 
    'lock-open': 'fa6s.lock-open', 
    'link-variant': 'mdi.link-variant', 

    'home': 'fa5s.home', 
    'paper-plane': 'fa6s.paper-plane', 
    'magnifying-glass-chart': 'fa6s.magnifying-glass-chart', 
    'people-group': 'fa6s.people-group', 
    'gas-pump': 'fa6s.gas-pump', 
    'undo': 'fa5s.undo', 
    'check': 'fa6s.check', 
    'clock': 'fa6.clock', 
    'play': 'fa6s.play', 
    'hourglass-half': 'fa5s.hourglass-half', 
    'pause': 'fa6s.pause', 
    'clock': 'fa6s.clock', 
    'stop': 'fa6s.stop', 
    'box-archive': 'fa6s.box-archive', 
    'gear': 'fa6s.gear', 
    'rotate-right': 'fa6s.rotate-right', 
    'users-gear': 'fa6s.users-gear', 
    'fa5s.exclamation-triangle': 'fa5s.exclamation-triangle', 
    'shield-check-outline': 'mdi.shield-check-outline', 
    'paper-plane': 'fa6s.paper-plane', 
    'magnifying-glass-chart': 'fa6s.magnifying-glass-chart', 
    'check': 'fa6s.check', 
    'clipboard-check': 'fa6s.clipboard-check', 
    'hourglass': 'fa6.hourglass', 
    'lock': 'fa6s.lock', 
    'magnifying-glass': 'fa6s.magnifying-glass', 
    'lock-open-variant-outline': 'mdi6.lock-open-variant-outline', 
    'flask': 'fa6s.flask', 
    'lock-open': 'fa6s.lock-open', 
    'tags': 'fa6s.tags', 
    'file-lines': 'fa6s.file-lines', 
    'database': 'fa6s.database', 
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
