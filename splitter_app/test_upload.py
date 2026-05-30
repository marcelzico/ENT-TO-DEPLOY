import requests
import os
import time

def test_large_upload(file_path, url='http://localhost:8000/upload-large/'):
    """Test large file upload directly"""
    
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return
    
    file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
    print(f"Testing upload of {file_size_mb:.2f}MB file: {file_path}")
    
    # You'll need to add authentication if required
    # For testing, you might want to disable authentication temporarily
    
    with open(file_path, 'rb') as f:
        files = {'original_file': (os.path.basename(file_path), f, 'application/pdf')}
        
        start_time = time.time()
        try:
            response = requests.post(url, files=files, timeout=300)
            end_time = time.time()
            
            print(f"Response status: {response.status_code}")
            print(f"Response content: {response.text}")
            print(f"Upload time: {end_time - start_time:.2f} seconds")
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")

if __name__ == "__main__":
    # Test with your 190MB file
    test_large_upload('/path/to/your/190mb_file.pdf')