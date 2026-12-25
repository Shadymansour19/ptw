from pathlib import Path
import xml.etree.ElementTree as ET
import subprocess



ASSETS_DIR = Path(__file__).resolve().parent
OUTPUT_QRC_FILE = ASSETS_DIR / "resources.qrc"
OUTPUT_RC_FILE  = ASSETS_DIR / "resources_rc.py"
RCC = "/usr/lib/qt6/libexec/rcc"


def add_resource(root, prefix, files):
    """Add a resource group to the QRC document."""
    resource = ET.SubElement(root, "qresource", prefix=prefix)

    for alias, file_path in files:
        element = ET.SubElement(resource, "file", alias=alias)
        element.text = file_path.relative_to(ASSETS_DIR).as_posix()


def collect_icons():
    """Collect light and dark icons with theme-based aliases."""
    icons = []

    for theme in ("light", "dark"):
        folder = ASSETS_DIR / "icons" / theme

        if not folder.exists():
            print(f"Warning: Missing folder: {folder}")
            continue

        for file_path in sorted(folder.rglob("*.svg")):
            alias = f"{theme}-{file_path.name}"
            icons.append((alias, file_path))

    return icons


def collect_files(folder_name, extensions=None):
    """Collect files recursively from a folder."""
    folder = ASSETS_DIR / folder_name

    if not folder.exists():
        print(f"Warning: Missing folder: {folder}")
        return []

    files = []

    for file_path in sorted(folder.rglob("*")):
        if not file_path.is_file():
            continue

        if extensions and file_path.suffix.lower() not in extensions:
            continue

        files.append((file_path.name, file_path))

    return files


def generate_qrc():
    root = ET.Element("RCC")

    # Icons: /icons/light-home.svg, /icons/dark-home.svg
    add_resource(root, "/icons", collect_icons())

    # Fonts: /fonts/NotoNaskhArabic-Regular.ttf
    add_resource(root, "/fonts", collect_files("fonts", {".ttf", ".otf"}))

    # Sounds: /sounds/alarm.wav
    add_resource(root, "/sounds", collect_files("sounds"))

    # Logos: /logos/ptw-logo.png
    add_resource(root, "/logos", collect_files("logos"))

    ET.indent(root, space="    ")

    tree = ET.ElementTree(root)
    tree.write(
        OUTPUT_QRC_FILE,
        encoding="utf-8",
        xml_declaration=True
    )

    subprocess.run([RCC, '-g', 'python', str(OUTPUT_QRC_FILE), "-o", str(OUTPUT_RC_FILE)], check=True)

    content = OUTPUT_RC_FILE.read_text(encoding="utf-8")
    content = content.replace("from PySide6 import QtCore", "from PyQt6 import QtCore", 1)
    OUTPUT_RC_FILE.write_text(content, encoding="utf-8")
    

    print(f"\nQRC generated successfully: {OUTPUT_QRC_FILE}")
    print(f"RC generated successfully: {OUTPUT_RC_FILE}")
    print(f"Icons  : {len(collect_icons())}")
    print(f"Fonts  : {len(collect_files('fonts', {'.ttf', '.otf'}))}")
    print(f"Sounds : {len(collect_files('sounds'))}")
    print(f"Logos  : {len(collect_files('logos'))}")


if __name__ == "__main__":
    generate_qrc()
