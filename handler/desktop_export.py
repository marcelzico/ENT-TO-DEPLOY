# handler/desktop_export.py
import os
import shutil
import logging
import re

logger = logging.getLogger(__name__)

# Base path – adapts to current user's desktop
MEDZONE_ROOT = os.path.join(os.path.expanduser("~"), "Desktop", "medzone-documents")

def sanitize_folder_name(name):
    """Remove invalid filesystem characters, trim, limit length."""
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = name.strip('. ')
    if len(name) > 200:
        name = name[:200]
    return name or "unnamed"

def ensure_medzone_folder(level, unite):
    """Create ~/Desktop/medzone-documents/splitted/level/unite/ if needed."""
    level_safe = sanitize_folder_name(level)
    unite_safe = sanitize_folder_name(unite)
    folder = os.path.join(MEDZONE_ROOT, "splitted", level_safe, unite_safe)
    os.makedirs(folder, exist_ok=True)
    return folder

def get_unique_filename(dest_folder, filename):
    """If file exists, append (01), (02)... until unique."""
    base, ext = os.path.splitext(filename)
    counter = 1
    new_filename = filename
    while os.path.exists(os.path.join(dest_folder, new_filename)):
        new_filename = f"{base} ({counter:02d}){ext}"
        counter += 1
    return new_filename

def clean_export_filename(filename):
    """
    Remove leading numeric prefix (e.g., '001_') and optional 'shifted_'.
    (Copied from earlier in the file – ensure it's present.)
    """
    base, ext = os.path.splitext(filename)
    if base.startswith('shifted_'):
        base = base[8:]
    base = re.sub(r'^\d+_', '', base)
    return base + ext

def export_chapter_to_medzone(chapter):
    """
    Copy a chapter's raw file to the medzone structure.
    Returns destination path or None on failure.
    """
    try:
        if not chapter.chapter_file:
            logger.warning(f"Chapter {chapter.id} has no chapter_file")
            return None

        source_path = chapter.chapter_file.path
        if not os.path.exists(source_path):
            logger.warning(f"Source file not found: {source_path}")
            return None

        doc = chapter.document
        if not doc.level or not doc.unite:
            logger.warning(f"Document {doc.id} missing level or unite")
            return None

        dest_folder = ensure_medzone_folder(doc.level, doc.unite)
        original_filename = os.path.basename(chapter.chapter_file.name)
        clean_name = clean_export_filename(original_filename)
        unique_name = get_unique_filename(dest_folder, clean_name)
        dest_path = os.path.join(dest_folder, unique_name)

        shutil.copy2(source_path, dest_path)
        logger.info(f"Exported chapter {chapter.id} to {dest_path}")
        return dest_path
    except Exception as e:
        logger.error(f"Failed to export chapter {chapter.id} to medzone: {e}")
        return None

def export_shifted_chapter_to_medzone(chapter):
    """
    Copy a chapter's processed (shifted) file to the medzone structure under "shifted down".
    Returns destination path or None on failure.
    """
    try:
        if not chapter.processed_file:
            logger.warning(f"Chapter {chapter.id} has no processed_file")
            return None

        source_path = chapter.processed_file.path
        if not os.path.exists(source_path):
            logger.warning(f"Source file not found: {source_path}")
            return None

        doc = chapter.document
        if not doc.level or not doc.unite:
            logger.warning(f"Document {doc.id} missing level or unite")
            return None

        dest_folder = os.path.join(MEDZONE_ROOT, "shifted down",
                                    sanitize_folder_name(doc.level),
                                    sanitize_folder_name(doc.unite))
        os.makedirs(dest_folder, exist_ok=True)

        original_filename = os.path.basename(chapter.processed_file.name)
        clean_name = clean_export_filename(original_filename)
        unique_name = get_unique_filename(dest_folder, clean_name)
        dest_path = os.path.join(dest_folder, unique_name)

        shutil.copy2(source_path, dest_path)
        logger.info(f"Exported shifted chapter {chapter.id} to {dest_path}")
        return dest_path
    except Exception as e:
        logger.error(f"Failed to export shifted chapter {chapter.id} to medzone: {e}")
        return None

    