from database.models import IntigritiProgram
from mongoengine.queryset.visitor import Q
from datetime import datetime, timedelta

def retrieve_single_intigriti_program(program_id):
    return IntigritiProgram.objects(program_id=program_id).first()


"""
    program_url = StringField(required=True)
    name = StringField(required=True)
    maxBounty = IntField(required=True)
    confidentialityLevel = StringField(required=True)
    status = StringField(required=True)
    domains = [
        asset_id = StringField(required=True)
        type = StringField(required=True)
        endpoint = StringField(default=None)
        endpoint = StringField(default=None)
    ]
"""
def retrieve_intigriti_programs(
    name=None,
    program_url=None,
    maxBounty=None,
    confidentialityLevel=None,
    status=None,
    type=None,
    endpoint=None,
    tier=None,
    recently_changed=False
):
    # Start with an empty Q object
    query = Q()
    
    # Add filters for program attributes
    if name is not None:
        query &= Q(name=name)
    if program_url is not None:
        query &= Q(program_url=program_url)
    if maxBounty is not None:
        query &= Q(maxBounty=maxBounty)
    if confidentialityLevel is not None:
        query &= Q(confidentialityLevel=confidentialityLevel)
    if status is not None:
        query &= Q(status=status)

    # Add filters for embedded domains attributes
    if type is not None:
        query &= Q(domains__type=type)
    if endpoint is not None:
        query &= Q(domains__endpoint=endpoint)
    if tier is not None:
        query &= Q(domains__tier=tier)
    # Execute the query
    results = IntigritiProgram.objects(query)
    if recently_changed:
        twelve_hours_ago = datetime.now() - timedelta(hours=12)
        results = IntigritiProgram.objects(last_update__gt=twelve_hours_ago)
    return results

def retrieve_changed_in_hours(hours=24):

    cutoff_date = datetime.now() - timedelta(hours=hours)
    results = IntigritiProgram.objects(last_update__lt=cutoff_date)

    return results 
    