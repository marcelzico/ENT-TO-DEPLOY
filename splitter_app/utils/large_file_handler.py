import os
import warnings
import gc

class LargePDFProcessor:
    """Optimized processor for large PDF files with encryption support"""
    
    @staticmethod
    def get_pdf_page_count_fast(file_path):
        """
        Get PDF page count without loading entire file into memory.
        Handles encrypted PDFs gracefully.
        """
        try:
            # First try with PyPDF2
            return LargePDFProcessor._get_pages_pypdf2(file_path)
        except Exception as e:
            print(f"PyPDF2 failed: {e}, trying alternative methods...")
            
            # Try with pdfplumber
            try:
                return LargePDFProcessor._get_pages_pdfplumber(file_path)
            except:
                pass
            
            # Try with pikepdf
            try:
                return LargePDFProcessor._get_pages_pikepdf(file_path)
            except:
                pass
            
            # Final fallback: estimate from file size
            return LargePDFProcessor._estimate_pages(file_path)
    
    @staticmethod
    def _get_pages_pypdf2(file_path):
        """Get pages using PyPDF2 with error handling"""
        from PyPDF2 import PdfReader
        
        # Suppress warnings
        warnings.filterwarnings('ignore')
        
        try:
            with open(file_path, 'rb') as f:
                # Try without strict mode first
                reader = PdfReader(f, strict=False)
                
                # Check if PDF is encrypted
                if reader.is_encrypted:
                    print(f"PDF is encrypted, attempting to decrypt...")
                    try:
                        # Try empty password (some PDFs have empty password)
                        if reader.decrypt(''):
                            print("Decrypted with empty password")
                        else:
                            # Try common passwords
                            common_passwords = ['', 'password', '123456', 'admin']
                            for pwd in common_passwords:
                                if reader.decrypt(pwd):
                                    print(f"Decrypted with password: {pwd}")
                                    break
                    except Exception as e:
                        print(f"Decryption failed: {e}")
                        # Continue anyway - we might still get page count
                
                page_count = len(reader.pages)
                del reader
                gc.collect()
                return page_count
                
        except Exception as e:
            print(f"PyPDF2 error: {e}")
            raise
    
    @staticmethod
    def _get_pages_pdfplumber(file_path):
        """Get pages using pdfplumber"""
        try:
            import pdfplumber
            with pdfplumber.open(file_path) as pdf:
                return len(pdf.pages)
        except ImportError:
            print("pdfplumber not installed")
            raise
        except Exception as e:
            print(f"pdfplumber error: {e}")
            raise
    
    @staticmethod
    def _get_pages_pikepdf(file_path):
        """Get pages using pikepdf (good for encrypted PDFs)"""
        try:
            import pikepdf
            with pikepdf.open(file_path) as pdf:
                return len(pdf.pages)
        except ImportError:
            print("pikepdf not installed")
            raise
        except Exception as e:
            print(f"pikepdf error: {e}")
            raise
    
    @staticmethod
    def _estimate_pages(file_path):
        """Estimate pages based on file size"""
        file_size = os.path.getsize(file_path)
        
        # Rough estimates based on typical PDFs:
        # - Text-heavy PDF: ~100KB per page
        # - Image-heavy PDF: ~500KB per page
        # - Mixed content: ~250KB per page
        
        # Use 250KB per page as default
        estimated = max(1, int(file_size / (250 * 1024)))
        
        print(f"Estimated pages: {estimated} (based on file size: {file_size/(1024*1024):.1f}MB)")
        return estimated
    
    @staticmethod
    def can_decrypt_pdf(file_path):
        """Check if we can decrypt a PDF"""
        try:
            from PyPDF2 import PdfReader
            with open(file_path, 'rb') as f:
                reader = PdfReader(f, strict=False)
                if not reader.is_encrypted:
                    return True
                
                # Try to decrypt
                try:
                    return reader.decrypt('') or any(
                        reader.decrypt(pwd) 
                        for pwd in ['password', '123456', 'admin']
                    )
                except:
                    return False
        except:
            return False
        
        