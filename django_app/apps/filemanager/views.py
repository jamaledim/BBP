from django.shortcuts import render, redirect
from django.urls import reverse_lazy
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.urls import reverse_lazy
from django.http import JsonResponse, FileResponse, HttpResponseNotFound, HttpResponseBadRequest

from django_app.apps.filemanager.models import UploadedFile, UploadForm
from django_app.apps.filemanager.utils.uploader_funcs import human_readable_size

@login_required(login_url=reverse_lazy('dashboard:root'))
def home_view(request):
    form = UploadForm()
    uploaded_files = UploadedFile.objects.all()
    column_headers = ["Name", "Type", "Size", "Upload Date", "Actions"]
    for file in uploaded_files:
        file.h_file_size = human_readable_size(file.file_size)
    context = {
        "form": form,
        "uploaded_files": uploaded_files,
        "column_headers": column_headers
    }
    return render(request, 'filemanager/home.html', context)
    
@login_required(login_url=reverse_lazy('dashboard:root'))
@require_http_methods(["POST"])
def upload_view(request):
    form = UploadForm(request.POST, request.FILES)
    if form.is_valid():
        form.save()    
        return JsonResponse({"message" : f"{request.FILES.get('file').name} uploaded successfully."})
    else:
        return JsonResponse({"message" : f"Failed to upload {request.FILES.get('file').name}."}, status=400)


@login_required(login_url=reverse_lazy('dashboard:root'))
@csrf_exempt
@require_http_methods(["DELETE"])
def delete_file_view(request, file_id):
    try:
        deleting_file = UploadedFile.objects.get(file_id=file_id)
    except UploadedFile.DoesNotExist:
        return JsonResponse({'message': 'File not found.'}, status=404)

    deleting_file.delete()

    return JsonResponse({'message': f'{deleting_file.file.name} Deleted successfully.'})

    
@login_required(login_url=reverse_lazy('dashboard:root'))
def view_file_view(request, file_id):    
    try:
        viewing_file = UploadedFile.objects.get(file_id=file_id)
    except UploadedFile.DoesNotExist:
        return HttpResponseNotFound()
    
    print(f"view_path:{viewing_file.file.path}")
    try:
        f = open(viewing_file.file.path, "rb")    
        return FileResponse(f, content_type=viewing_file.file_mimetype)
    except FileNotFoundError:
        return HttpResponseNotFound()

    
@login_required(login_url=reverse_lazy('dashboard:root'))
def download_file_view(request, file_id):
    try:
        downloading_file = UploadedFile.objects.get(file_id=file_id)
    except UploadedFile.DoesNotExist:
        return HttpResponseNotFound("File not found in database.")

    try:
        f = open(downloading_file.file.path, "rb")
        response = FileResponse(
            f,
            as_attachment=True,
            filename=downloading_file.file_original_name,
            content_type=downloading_file.file_mimetype
        )
        return response
    except FileNotFoundError:
        return HttpResponseNotFound("File not found on disk.")
