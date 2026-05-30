from django.shortcuts import render, redirect, get_object_or_404
from django.http import FileResponse, HttpResponse
from django.contrib import messages
from django.conf import settings
import os
from .forms import DocumentUploadForm
from .models import DocumentProcess
from .services import DocumentProcessor

def upload_document(request):
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            # Save the document instance
            doc_instance = form.save(commit=False)
            doc_instance.save()
            
            try:
                # Process the document
                processed_path, heading_changes = DocumentProcessor.process_document(doc_instance)
                
                # Update the instance
                doc_instance.processed_file = processed_path
                doc_instance.original_headings = heading_changes['original']
                doc_instance.processed_headings = heading_changes['processed']
                doc_instance.processed_at = heading_changes['summary']['processed_at']
                doc_instance.save()
                
                messages.success(request, 'Document processed successfully!')
                return redirect('doc_processsor:process_detail', pk=doc_instance.pk)
                
            except Exception as e:
                messages.error(request, f'Error processing document: {str(e)}')
                doc_instance.delete()
    
    else:
        form = DocumentUploadForm()
    
    return render(request, 'doc_processor/upload.html', {'form': form})

def process_detail(request, pk):
    """View to show processing details and download options"""
    try:
        doc_process = DocumentProcess.objects.get(pk=pk)
        
        # Create zipped headings for the template
        original_headings = doc_process.original_headings or []
        processed_headings = doc_process.processed_headings or []
        
        # Zip the lists together for easier iteration in template
        zipped_headings = list(zip(original_headings, processed_headings))
        
        # Prepare context
        context = {
            'document': doc_process,
            'zipped_headings': zipped_headings,
            'original_headings': original_headings,
            'processed_headings': processed_headings,
            'total_headings': len(original_headings),
        }
        
        return render(request, 'doc_processor/detail.html', context)
    
    except DocumentProcess.DoesNotExist:
        messages.error(request, 'Document not found')
        return redirect('doc_processsor:upload_document')

def download_processed(request, pk):
    """Download the processed document"""
    try:
        doc_process = DocumentProcess.objects.get(pk=pk)
        
        if doc_process.processed_file:
            file_path = doc_process.processed_file.path
            if os.path.exists(file_path):
                response = FileResponse(
                    open(file_path, 'rb'),
                    content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                )
                response['Content-Disposition'] = f'attachment; filename="{os.path.basename(file_path)}"'
                return response
        
        messages.error(request, 'Processed file not found')
        return redirect('doc_processsor:process_detail', pk=pk)
    
    except DocumentProcess.DoesNotExist:
        messages.error(request, 'Document not found')
        return redirect('doc_processsor:upload_document')

def download_original(request, pk):
    """Download the original document"""
    try:
        doc_process = DocumentProcess.objects.get(pk=pk)
        
        if doc_process.original_file:
            file_path = doc_process.original_file.path
            if os.path.exists(file_path):
                response = FileResponse(
                    open(file_path, 'rb'),
                    content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                )
                response['Content-Disposition'] = f'attachment; filename="{os.path.basename(file_path)}"'
                return response
        
        messages.error(request, 'Original file not found')
        return redirect('doc_processsor:process_detail', pk=pk)
    
    except DocumentProcess.DoesNotExist:
        messages.error(request, 'Document not found')
        return redirect('doc_processsor:upload_document')