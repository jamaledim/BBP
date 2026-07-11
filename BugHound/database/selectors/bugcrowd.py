from database.models import BugcrowdProgram
from mongoengine.queryset.visitor import Q
from datetime import datetime, timedelta

def retrieve_single_bugcrowd_program(program_id):
    return BugcrowdProgram.objects(program_id=program_id).first()

def retrieve_bugcrowd_programs(
    name=None,
    accessStatus=None,
    category=None,
    inScope=False,
    asset_uri=None,
    asset_name=None,
    asset_category=None,
    asset_ipAddress=None,
    status=None,
    recently_changed=False,
):
    # Start with an empty Q object
    query = Q()
    
    # Add filters for program attributes
    if name is not None:
        query &= Q(name=name)
    if accessStatus is not None:
        query &= Q(accessStatus=accessStatus)
    if category is not None:
        query &= Q(category=category)
    if status is not None:
        query &= Q(status=status)
        
    # Add filters for program's target_groups
    if inScope is not None:
        query &= Q(target_groups__inScope=inScope)

    # Add filters for assets' attributes
    if asset_uri is not None:
        query &= Q(target_groups__targets__uri=asset_uri)
    if asset_name is not None:
        query &= Q(target_groups__targets__name=asset_name)
    if asset_category is not None:
        query &= Q(target_groups__targets__category=asset_category)
    if asset_ipAddress is not None:
        query &= Q(target_groups__targets__ipAddress=asset_ipAddress)
    
    # Execute the query
    results = BugcrowdProgram.objects(query)
    if recently_changed:
        twelve_hours_ago = datetime.now() - timedelta(hours=12)
        results = BugcrowdProgram.objects(last_update__gt=twelve_hours_ago)
    return results

def retrieve_bugcrowd_changed_in_hours(hours=24):
    cutoff_date = datetime.now() - timedelta(hours=hours)
    results = BugcrowdProgram.objects(last_update__lt=cutoff_date)
    return results
