from django_app.apps.controlpanel.models import ScanJob


def get_all_jobs(count=False):
    jobs = ScanJob.objects.all()
    
    if count:
        return jobs.count()
    return jobs

def get_job_by_id(scan_id):
    return ScanJob.objects.filter(scan_id=scan_id).first()

def get_jobs(
    program_id=None,
    scheduled_time=None,
    triggered_by=None,
    status=None,
    scan_type=None,
    count=False
):
    
    filters = {}
    
    if program_id:
        filters["program_id"] = program_id
    if scheduled_time:
        filters["scheduled_time"] = scheduled_time
    if triggered_by:
        filters["triggered_by"] = triggered_by
    if status:
        filters["status"] = status
    if scan_type:
        filters["scan_type"] = scan_type
    
    jobs = ScanJob.objects.filter(**filters)
    
    if count:
        return jobs.count()
    return jobs

def get_last_completed_job(time=False, program_id=None):
    filters = {}
    if program_id:
        filters["program_id"] = program_id     
    last_completed_job = ScanJob.objects.filter(status="success", **filters).order_by('-finished_at').first()
    if not last_completed_job:
        return None
    if time:
        return last_completed_job.finished_at
    return  last_completed_job

def get_next_queued_job(time=False, program_id=None):
    filters = {}
    if program_id:
        filters["program_id"] = program_id         
    next_job_on_queue = ScanJob.objects.filter(status="queued", **filters).order_by('scheduled_time').first()
    
    if not next_job_on_queue:
        return None
    if time:
        return next_job_on_queue.scheduled_time
    return  next_job_on_queue