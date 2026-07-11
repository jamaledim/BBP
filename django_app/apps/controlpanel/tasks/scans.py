import threading
import time

from django_app.apps.controlpanel.models import ScanJob, ScanResult
from django_app.apps.controlpanel.tasks.subdomains import scan_subdomains
from django_app.apps.controlpanel.tasks.http import scan_http_services
from django_app.apps.controlpanel.tasks.lives import scan_lives
from django_app.apps.controlpanel.tasks.nuclei import run_nuclei
from bbpanel_watch.database.selectors import (
        get_subdomains,
        get_lives,
        get_http_services
)


class Scan():
    
    def __init__(self, job: ScanJob):
        self.job = job
    
    def run(self) -> None:
        """Automatically dispatch to correct scan method based on scan_type."""
        method_name = f"scan_{self.job.scan_type}"
        scan_method = getattr(self, method_name, None)
        if scan_method is None:
            raise ValueError(f"No scan method defined for: {self.job.scan_type}")
        
        scan_method()
    
    def scan_subdomain_enum(self) -> None:
        """Handle subdomain enumeration"""
        
        params = self.job.scan_parameters # scope, mode, providers
        
        scope = params.get('scope')
        mode = params.get('mode')
        providers = params.get('providers', [])
        active_type = params.get('active_type', None)
        
        scan_subdomains(scope=scope, mode=mode, providers=providers, active_type=active_type)
        subdomain_scan_job = run_scan_job(self.job.scan_id)
        subdomains = get_subdomains(scope=scope)
        
        for subdomain in subdomains:
            ScanResult.objects.create(
                scan_job = self.job,
                status = "success",
                result_data = {
                    "result_type": "subdomain",
                    "result": subdomain
                }
            )
        
    def scan_subdomain_live(self):
        params = self.job.scan_parameters # scope
        scope = params.get("scope")
        
        scan_lives(scope)
        
        lives = get_lives(scope=scope)
        for live in lives:
            ScanResult.objects.create(
                scan_job = self.job,
                status = "success",
                result_data = {
                    "result_type": "live",
                    "result": live
                }                
            )

    def scan_http_service(self) -> None:
        params = self.job.scan_parameters
        scope = params.get('scope')
        
        scan_http_services(scope)
        http_services = get_http_services(scope=scope)
        for service in http_services:
             ScanResult.objects.create(
                scan_job = self.job,
                status = "success",
                result_data = {
                    "result_type": "http",
                    "result": service
                }                
            )           
        
        
    # def nuclei(self) -> None:
    #     params = self.job.scan_parameters
    #     scope = self.get('scope')
        
    #     run_nuclei(scope)

    
def run_scan_job(job_id):
    """Launch scan in a new thread."""
    thread = threading.Thread(target=_scan_runner, args=(job_id,))
    thread.start()

def _scan_runner(job_id):
    """The internal background runner."""
    job = ScanJob.objects.get(id=job_id)
    try:
        job.status = 'running'
        job.save()

        scanner = Scan(job)
        scanner.run()

        job.status = 'completed'
        job.save()

    except Exception as e:
        job.status = 'failed'
        job.log += f"\nError: {str(e)}"
        job.save()