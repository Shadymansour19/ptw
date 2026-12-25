
from pathlib import Path

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QSize, QRect
from PyQt6.QtGui import QPainter
from PyQt6.QtSvg import QSvgGenerator

import qtawesome as qta
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from functools import lru_cache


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
    'circle-exclamation': 'fa6s.circle-exclamation', 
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
    'copy': 'fa6s.copy', 
    'clipboard': 'fa6s.clipboard', 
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
    'download': 'msc.cloud-download', 
    'upload': 'msc.cloud-upload', 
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

    'linkedin': 'fa6b.linkedin-in',
    'github': 'fa6b.github', 
    'whatsapp': 'fa6b.whatsapp', 
    'email': 'fa6s.envelope', 
}

COLORS = {
    "light": "#222020",
    "dark": "#DEDCDC",
}

OUTPUT_DIR = Path(__file__).resolve().parent / "icons"
ICON_SIZE = 64


@lru_cache(maxsize=None)
def _load_font_for_prefix(prefix: str) -> TTFont:
    iconic = qta._instance()
    fonts_dir = Path(qta.__file__).resolve().parent / "fonts"

    # 1. Check if QtAwesome stores the filename directly in its font metadata
    if hasattr(iconic, "fonts") and prefix in iconic.fonts:
        font_info = iconic.fonts[prefix]
        # font_info is typically a tuple/list containing the ttf filename
        for item in (font_info if isinstance(font_info, (list, tuple)) else [font_info]):
            if isinstance(item, str) and item.endswith(".ttf"):
                candidate = fonts_dir / item
                if candidate.exists():
                    return TTFont(candidate)

    # 2. Otherwise match by inspecting the TTF's internal name table
    target_family = iconic.fontname[prefix].lower()
    for ttf_path in fonts_dir.glob("*.ttf"):
        tt = TTFont(ttf_path)
        names = {
            record.toUnicode().lower()
            for record in tt["name"].names
            if record.nameID in (1, 4, 16)
        }
        if any(target_family in n or n in target_family for n in names):
            return tt

    raise FileNotFoundError(f"Could not find TTF file for prefix '{prefix}' in {fonts_dir}")


def export_icon(icon_name, filename, color):
    output = filename.parent / f"{filename.stem}.svg"

    iconic = qta._instance()
    prefix, name = icon_name.split(".")
    char = iconic.charmap[prefix][name]

    tt = _load_font_for_prefix(prefix)
    cmap = tt.getBestCmap()
    glyph_name = cmap[ord(char)]
    glyph_set = tt.getGlyphSet()

    pen = SVGPathPen(glyph_set)
    glyph_set[glyph_name].draw(pen)

    ascent = tt["hhea"].ascent
    descent = tt["hhea"].descent
    height = ascent - descent
    advance = tt["hmtx"][glyph_name][0]

    scale = ICON_SIZE / height
    tx = (ICON_SIZE - advance * scale) / 2
    ty = ascent * scale

    svg_content = (
        f'<svg xmlns="http://w3.org" '
        f'width="{ICON_SIZE}" height="{ICON_SIZE}" viewBox="0 0 {ICON_SIZE} {ICON_SIZE}">\n'
        f'  <path d="{pen.getCommands()}" fill="{color}" '
        f'transform="translate({tx:.2f}, {ty:.2f}) scale({scale:.5f}, -{scale:.5f})"/>\n'
        f'</svg>\n'
    )
    output.write_text(svg_content, encoding="utf-8")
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
