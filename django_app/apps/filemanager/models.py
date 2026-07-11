import uuid
import os
import hashlib

from django.db import models
from django import forms
from django_app.apps.filemanager.utils.uploader_funcs import upload_to, get_mime_type
from django_app.core import settings


class UploadedFile(models.Model):
    file_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file = models.FileField(upload_to=upload_to)
    file_original_name = models.CharField(max_length=255)
    file_size = models.PositiveIntegerField()
    file_checksum = models.CharField(max_length=255, editable=False)
    file_mimetype = models.CharField(max_length=255, editable=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    def save(self, *args, **kwargs):
        if self.file:
            if not self.file_original_name:
                self.file_original_name = os.path.basename(self.file.name)

            if not self.file_size:
                self.file_size = self.file.size

            if not self.file_mimetype:
                self.file_mimetype = get_mime_type(self.file)
            
            if not self.file_checksum:
                self.file.seek(0)
                sha256 = hashlib.sha256()
                for chunk in self.file.chunks():
                    sha256.update(chunk)
                self.file_checksum = sha256.hexdigest()
        
        super().save(*args, **kwargs)
        
    def delete(self, *args, **kwargs):
        if self.file:
            if self.file.path:
                os.remove(settings.BASE_DIR / self.file.path)
        super().delete(*args, **kwargs)
            
class UploadForm(forms.ModelForm):
    class Meta:
        model = UploadedFile
        fields = ['file']