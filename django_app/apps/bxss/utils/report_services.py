from django_app.apps.bxss.models import Report

def get_report_by_id(report_id):
    try:
        report = Report.objects.get(id=report_id)
        return report
    except Exception:
        return None