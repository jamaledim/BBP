import os
import magic

def upload_to(instance, filename):
    ext = filename.split('.')[-1]
    new_filename = f"{instance.file_id}.{ext}"
    return os.path.join('uploads', new_filename)

def get_mime_type(file):
    """
    Get MIME by reading the header of the file
    """
    initial_pos = file.tell()
    file.seek(0)
    mime_type = magic.from_buffer(file.read(2048), mime=True)
    file.seek(initial_pos)
    return mime_type

def human_readable_size(size_bytes):
    """
    Converts a file size in bytes into a human-readable string (e.g., KB, MB, GB).
    """
    if size_bytes == 0:
        return "0 B"

    size_units = ["B", "KB", "MB", "GB", "TB", "PB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_units) - 1:
        size_bytes /= 1024.0
        i += 1

    return f"{size_bytes:.2f} {size_units[i]}"
