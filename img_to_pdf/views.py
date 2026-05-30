from django.shortcuts import render, redirect
from django.http import HttpResponse, FileResponse, JsonResponse
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from .forms import ImageUploadForm
from .models import ImageConversion
import os
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4, legal, A3
from PIL import Image
import json
import uuid
import logging

# Set up logging
logger = logging.getLogger(__name__)

# Mapping for page sizes
PAGE_SIZES = {
    'A4': A4,
    'Letter': letter,
    'Legal': legal,
    'A3': A3,
}

def home(request):
    form = ImageUploadForm()
    return render(request, 'img_to_pdf/home.html', {'form': form})

@csrf_exempt  # Temporarily disable CSRF for debugging
def upload_and_convert(request):
    logger.info("Upload and convert view called")
    
    if request.method == 'POST':
        logger.info(f"POST data keys: {list(request.POST.keys())}")
        logger.info(f"FILES data keys: {list(request.FILES.keys())}")
        
        # Check if we have any files
        if 'images' in request.FILES:
            logger.info(f"Number of uploaded files: {len(request.FILES.getlist('images'))}")
            for i, file in enumerate(request.FILES.getlist('images')):
                logger.info(f"File {i}: {file.name}, size: {file.size}, type: {file.content_type}")
        
        if 'camera_images' in request.POST:
            logger.info("Camera images found in POST data")
            try:
                camera_data = json.loads(request.POST['camera_images'])
                logger.info(f"Number of camera images: {len(camera_data)}")
            except json.JSONDecodeError as e:
                logger.error(f"Error parsing camera images JSON: {e}")
        
        form = ImageUploadForm(request.POST, request.FILES)
        
        if form.is_valid():
            logger.info("Form is valid")
            
            # Get form data
            title = form.cleaned_data.get('title', '')
            images = request.FILES.getlist('images')
            page_size = form.cleaned_data.get('page_size', 'A4')
            orientation = form.cleaned_data.get('orientation', 'portrait')
            
            image_paths = []
            
            # Handle uploaded files
            if images:
                logger.info(f"Processing {len(images)} uploaded images")
                for image in images:
                    try:
                        # Generate unique filename
                        ext = image.name.split('.')[-1] if '.' in image.name else 'jpg'
                        filename = f"{uuid.uuid4()}.{ext}"
                        filepath = os.path.join(settings.MEDIA_ROOT, 'uploads', filename)
                        
                        # Create directory if it doesn't exist
                        os.makedirs(os.path.dirname(filepath), exist_ok=True)
                        
                        # Save the image
                        with open(filepath, 'wb+') as destination:
                            for chunk in image.chunks():
                                destination.write(chunk)
                        
                        logger.info(f"Saved uploaded image to: {filepath}")
                        image_paths.append(f'uploads/{filename}')
                        
                    except Exception as e:
                        logger.error(f"Error saving uploaded image: {e}")
            
            # Handle camera images (base64)
            if 'camera_images' in request.POST and request.POST['camera_images']:
                try:
                    camera_images_data = json.loads(request.POST['camera_images'])
                    logger.info(f"Processing {len(camera_images_data)} camera images")
                    
                    for i, base64_data in enumerate(camera_images_data):
                        try:
                            if base64_data.startswith('data:image'):
                                # Remove data URL prefix
                                base64_data = base64_data.split(',')[1]
                            
                            import base64
                            img_data = base64.b64decode(base64_data)
                            
                            # Generate unique filename
                            filename = f"camera_{uuid.uuid4()}.jpg"
                            filepath = os.path.join(settings.MEDIA_ROOT, 'uploads', filename)
                            
                            # Create directory if it doesn't exist
                            os.makedirs(os.path.dirname(filepath), exist_ok=True)
                            
                            # Save the image
                            with open(filepath, 'wb') as f:
                                f.write(img_data)
                            
                            logger.info(f"Saved camera image {i} to: {filepath}")
                            image_paths.append(f'uploads/{filename}')
                            
                        except Exception as e:
                            logger.error(f"Error processing camera image {i}: {e}")
                            
                except json.JSONDecodeError as e:
                    logger.error(f"Error parsing camera images: {e}")
                except Exception as e:
                    logger.error(f"Error with camera images: {e}")
            
            logger.info(f"Total images to convert: {len(image_paths)}")
            
            if not image_paths:
                logger.error("No images to convert")
                return render(request, 'img_to_pdf/home.html', {
                    'form': form,
                    'error': 'Please upload or capture at least one image.'
                })
            
            # Convert to PDF
            try:
                logger.info(f"Converting {len(image_paths)} images to PDF")
                pdf_buffer = convert_images_to_pdf(image_paths, page_size, orientation)
                logger.info("PDF conversion successful")
                
                # Generate unique filename for PDF
                pdf_filename = f"{uuid.uuid4()}.pdf"
                pdf_path = os.path.join(settings.MEDIA_ROOT, 'pdfs', pdf_filename)
                
                # Create directory if it doesn't exist
                os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
                
                # Save PDF to file
                with open(pdf_path, 'wb') as f:
                    f.write(pdf_buffer.getvalue())
                
                logger.info(f"PDF saved to: {pdf_path}")
                
                # Return PDF for download
                response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
                response['Content-Disposition'] = f'attachment; filename="{pdf_filename}"'
                logger.info("Returning PDF response")
                
                return response
                
            except Exception as e:
                logger.error(f"Error during PDF conversion: {e}")
                import traceback
                logger.error(traceback.format_exc())
                
                return render(request, 'img_to_pdf/home.html', {
                    'form': form,
                    'error': f'Error converting images to PDF: {str(e)}'
                })
        else:
            logger.error(f"Form errors: {form.errors}")
            return render(request, 'img_to_pdf/home.html', {
                'form': form,
                'error': 'Please correct the errors below.'
            })
    
    logger.error("Not a POST request")
    return redirect('img_to_pdf:home')

def convert_images_to_pdf(image_paths, page_size='A4', orientation='portrait'):
    """Convert images to PDF using ReportLab"""
    logger.info(f"Starting PDF conversion: {len(image_paths)} images")
    
    # Create PDF in memory
    buffer = BytesIO()
    
    # Get page size
    pagesize = PAGE_SIZES.get(page_size, A4)
    
    # Swap dimensions for landscape
    if orientation == 'landscape':
        pagesize = (pagesize[1], pagesize[0])
    
    logger.info(f"Page size: {pagesize}, Orientation: {orientation}")
    
    # Create canvas
    c = canvas.Canvas(buffer, pagesize=pagesize)
    
    for i, img_path in enumerate(image_paths):
        full_path = os.path.join(settings.MEDIA_ROOT, img_path)
        logger.info(f"Processing image {i+1}: {full_path}")
        
        if not os.path.exists(full_path):
            logger.error(f"Image file not found: {full_path}")
            continue
        
        try:
            # Open and process image
            img = Image.open(full_path)
            img_width, img_height = img.size
            logger.info(f"Image dimensions: {img_width}x{img_height}")
            
            # Calculate image dimensions to fit page
            page_width, page_height = pagesize
            logger.info(f"Page dimensions: {page_width}x{page_height}")
            
            # Calculate aspect ratios
            img_aspect = img_width / img_height
            page_aspect = page_width / page_height
            
            # Calculate scaling to fit page with margins
            margin = 50
            available_width = page_width - (2 * margin)
            available_height = page_height - (2 * margin)
            
            if img_width > available_width or img_height > available_height:
                # Scale down to fit
                width_ratio = available_width / img_width
                height_ratio = available_height / img_height
                scale = min(width_ratio, height_ratio)
                
                display_width = img_width * scale
                display_height = img_height * scale
                logger.info(f"Scaled to fit: {display_width}x{display_height}")
            else:
                display_width = img_width
                display_height = img_height
            
            # Center the image
            x = (page_width - display_width) / 2
            y = (page_height - display_height) / 2
            logger.info(f"Position: ({x}, {y})")
            
            # Draw image on PDF
            c.drawImage(
                full_path,
                x, y,
                width=display_width,
                height=display_height,
                preserveAspectRatio=True,
                mask='auto'
            )
            
            logger.info(f"Image {i+1} added to PDF")
            
            # Add a new page for the next image
            c.showPage()
            
        except Exception as e:
            logger.error(f"Error processing image {img_path}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # Continue with next image
    
    logger.info("Saving PDF canvas")
    c.save()
    
    # Move buffer position to start
    buffer.seek(0)
    
    # Check if PDF has content
    pdf_size = len(buffer.getvalue())
    logger.info(f"PDF size: {pdf_size} bytes")
    
    if pdf_size == 0:
        raise Exception("Generated PDF is empty")
    
    return buffer

def test_conversion(request):
    """Test endpoint to check if PDF conversion works"""
    # Create a simple test PDF
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    c.drawString(100, 750, "Test PDF from Django")
    c.drawString(100, 700, "If you can see this, PDF generation works!")
    c.showPage()
    c.save()
    
    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="test.pdf"'
    return response


def download_pdf(request, pdf_id):
    try:
        conversion = ImageConversion.objects.get(id=pdf_id)
        pdf_path = os.path.join(settings.MEDIA_ROOT, str(conversion.pdf_file))
        
        if os.path.exists(pdf_path):
            return FileResponse(open(pdf_path, 'rb'), 
                              content_type='application/pdf',
                              filename=f'converted_{pdf_id}.pdf')
    except:
        pass
    
    return redirect('img_to_pdf:home')

