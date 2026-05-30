from django.shortcuts import render, redirect
from django.http import FileResponse, HttpResponse
from django.contrib import messages
from django.conf import settings
import os
from .forms import DocumentUploadForm, MultipleDocumentUploadForm
from .models import DocumentProcess
from .services import DocumentProcessor 

def home(request):
    """Home page with options"""
    return render(request, 'heading_manipulation/home.html')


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
                
                messages.success(request, f'Document processed successfully using {doc_instance.get_process_type_display()}!')
                return redirect('heading_manipulation:process_detail', pk=doc_instance.pk)
                
            except Exception as e:
                messages.error(request, f'Error processing document: {str(e)}')
                doc_instance.delete()
    
    else:
        # GET request - check if process type is specified in URL
        initial_data = {}
        process_type = request.GET.get('type', '')
        
        if process_type in ['shift_up', 'shift_down']:
            initial_data['process_type'] = process_type
        
        form = DocumentUploadForm(initial=initial_data)
    
    # Get the selected process type for display
    selected_type = request.GET.get('type', 'shift_up')
    
    context = {
        'form': form,
        'selected_type': selected_type,
        'is_shift_up': selected_type == 'shift_up',
        'is_shift_down': selected_type == 'shift_down',
    }
    
    return render(request, 'heading_manipulation/upload.html', context)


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
            'process_type_display': doc_process.get_process_type_display(),
            'is_shift_up': doc_process.process_type == 'shift_up',
        }
         
        return render(request, 'heading_manipulation/detail.html', context)
    
    except DocumentProcess.DoesNotExist:
        messages.error(request, 'Document not found')
        return redirect('heading_manipulation:home')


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
        return redirect('heading_manipulation:process_detail', pk=pk)
    
    except DocumentProcess.DoesNotExist:
        messages.error(request, 'Document not found')
        return redirect('heading_manipulation:home')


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
        return redirect('heading_manipulation:process_detail', pk=pk)
    
    except DocumentProcess.DoesNotExist:
        messages.error(request, 'Document not found')
        return redirect('heading_manipulation:home')
    

def upload_multiple(request):
    if request.method == 'POST':
        form = MultipleDocumentUploadForm(request.POST, request.FILES)
        print("POST received, form.is_valid() =", form.is_valid())   # or use logging
        if form.is_valid():
            process_type = form.cleaned_data['process_type']
            files = form.cleaned_data['files']  # list of UploadedFile
            created_ids = []
            for uploaded_file in files:
                # Create DocumentProcess instance
                doc_instance = DocumentProcess(
                    original_file=uploaded_file,
                    process_type=process_type
                )
                doc_instance.save()  # save to get file stored
                try:
                    # Process the document
                    processed_path, heading_changes = DocumentProcessor.process_document(doc_instance)
                    # Update instance
                    doc_instance.processed_file = processed_path
                    doc_instance.original_headings = heading_changes['original']
                    doc_instance.processed_headings = heading_changes['processed']
                    doc_instance.processed_at = heading_changes['summary']['processed_at']
                    doc_instance.save()
                    created_ids.append(doc_instance.pk)
                except Exception as e:
                    # Handle error: maybe delete the instance and continue, or collect errors
                    # For simplicity, delete and add error message
                    doc_instance.delete()
                    messages.error(request, f'Error processing {uploaded_file.name}: {str(e)}')
            if created_ids:
                # Store IDs in session for batch results
                request.session['last_batch_ids'] = created_ids
                return redirect('heading_manipulation:batch_results')
            else:
                messages.error(request, 'No documents were successfully processed.')
                return redirect('heading_manipulation:upload_multiple')
        
        else:
            print("Form errors:", form.errors)

    else:
        initial = {}
        process_type = request.GET.get('type', '')
        if process_type in ['shift_up', 'shift_down']:
            initial['process_type'] = process_type
        form = MultipleDocumentUploadForm(initial=initial)
    return render(request, 'heading_manipulation/upload_multiple.html', {'form': form})


def batch_results(request):
    ids = request.session.get('last_batch_ids', [])
    documents = DocumentProcess.objects.filter(pk__in=ids).order_by('-created_at')
    # Clear session so that refresh doesn't show same batch
    # But maybe we want to keep it? We can leave it and allow user to navigate away.
    # We'll keep it but provide a way to clear later.
    return render(request, 'heading_manipulation/batch_results.html', {'documents': documents})
