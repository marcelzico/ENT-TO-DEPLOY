# external_storage.py
import os
import shutil
import logging
from django.conf import settings
from .models import Chapter

logger = logging.getLogger(__name__)

def get_export_root():
    """Return the base directory for exports, from environment or settings."""
    return os.environ.get('EXPORT_STORAGE_ROOT', getattr(settings, 'EXPORT_STORAGE_ROOT', None))

def copy_chapter_to_export(chapter, subfolder='split'):
    """
    Copy a chapter's file to an external export folder.
    subfolder: 'split' for raw chapters, 'shifted' for processed chapters.
    Returns the export path or None if export root not set.
    """
    export_root = get_export_root()
    if not export_root:
        return None

    # Determine source file path
    if subfolder == 'split':
        source_field = chapter.chapter_file
    elif subfolder == 'shifted':
        source_field = chapter.processed_file
    else:
        raise ValueError("subfolder must be 'split' or 'shifted'")

    if not source_field or not source_field.name:
        return None

    # Build source absolute path (using Django's storage)
    try:
        source_path = source_field.path
    except NotImplementedError:
        # If using remote storage, you might need to download first; for local, path works.
        source_path = os.path.join(settings.MEDIA_ROOT, source_field.name)

    if not os.path.exists(source_path):
        logger.warning(f"Source file not found: {source_path}")
        return None

    # Build destination path: export_root / document_name_id / subfolder / filename
    doc = chapter.document
    doc_folder = f"{clean_filename(doc.original_filename)}_{doc.id}"
    filename = os.path.basename(source_field.name)
    dest_dir = os.path.join(export_root, doc_folder, subfolder)
    dest_path = os.path.join(dest_dir, filename)

    os.makedirs(dest_dir, exist_ok=True)
    shutil.copy2(source_path, dest_path)
    logger.info(f"Copied {source_path} to {dest_path}")
    return dest_path

def export_document_chapters(document, include_shifted=True):
    """
    Export all chapters of a document to external storage.
    Returns list of exported paths.
    """
    exported = []
    chapters = document.chapters.all()
    for ch in chapters:
        path = copy_chapter_to_export(ch, 'split')
        if path:
            exported.append(path)
        if include_shifted and ch.processed_file:
            path = copy_chapter_to_export(ch, 'shifted')
            if path:
                exported.append(path)
    return exported

# Reuse the clean_filename from document_processor to keep consistent naming
def clean_filename(name, max_length=50):
    import re
    name = re.sub(r'[^\w\s-]', '', name).strip()
    name = re.sub(r'[-\s]+', '_', name)
    if len(name) > max_length:
        name = name[:max_length]
    return name

    