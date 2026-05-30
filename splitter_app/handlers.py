import os
import tempfile
from django.core.files.uploadhandler import TemporaryFileUploadHandler
from django.core.files.uploadedfile import TemporaryUploadedFile
import logging

logger = logging.getLogger(__name__)

class LargeFileUploadHandler(TemporaryFileUploadHandler):
    """
    Custom upload handler for large files.
    Writes directly to disk to avoid memory issues.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.chunk_size = 10 * 1024 * 1024  # 10MB chunks
        self.total_size = 0
        self.received_size = 0
        self.activated = False  # Explicitly set activated attribute
        
    def handle_raw_input(self, input_data, META, content_length, boundary, encoding=None):
        """
        Handle the raw input from the client.
        """
        self.total_size = content_length
        logger.info(f"LargeFileUploadHandler: Starting upload of {content_length / (1024*1024):.2f}MB file")
        
        # Always activate for testing
        self.activated = True
        return None
    
    def new_file(self, field_name, file_name, content_type, content_length, charset=None, content_type_extra=None):
        """
        Create a new file.
        """
        super().new_file(field_name, file_name, content_type, content_length, charset, content_type_extra)
        logger.info(f"LargeFileUploadHandler: Creating new file: {file_name}")
        
        # Create a temporary file
        self.file = TemporaryUploadedFile(
            file_name, content_type, 0, charset, content_type_extra
        )
    
    def receive_data_chunk(self, raw_data, start):
        """
        Write each data chunk.
        """
        if not self.activated:
            logger.debug(f"Handler not activated, passing through")
            return raw_data
        
        self.received_size += len(raw_data)
        progress = (self.received_size / self.total_size) * 100
        
        # Log progress every 10%
        if int(progress) % 10 == 0 and progress > 0:
            logger.info(f"Upload progress: {progress:.1f}% ({self.received_size/(1024*1024):.1f}MB/{self.total_size/(1024*1024):.1f}MB)")
        
        # Write to the temporary file
        if hasattr(self, 'file'):
            self.file.write(raw_data)
        
        return None  # We've consumed the data
    
    def file_complete(self, file_size):
        """
        File upload is complete.
        """
        logger.info(f"Upload complete. File size: {file_size/(1024*1024):.2f}MB")
        
        if hasattr(self, 'file'):
            self.file.seek(0)
            self.file.size = file_size
            return self.file
        
        return None