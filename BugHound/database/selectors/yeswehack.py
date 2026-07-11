from database.models import IntigritiProgram
from mongoengine.queryset.visitor import Q
from datetime import datetime, timedelta

def retrieve_single_intigriti_program(program_id):
    return IntigritiProgram.objects(program_id=program_id).first()


"""
    title = StringField()
    bounty = BooleanField(default=False)
    disabled = BooleanField(default=False)
    archived = BooleanField(default=False)
    scopes = [
        scope_id = StringField()
        scope = StringField()
        scope_type = StringField()
        asset_value = StringField()        
    ]
"""
def retrieve_intigriti_programs(
    title=None,
    slug=None,
    bounty=False,
    disabled=None,
    archived=None,
    scope_type=None,
    scope=None,
    asset_value=None,
    recently_changed=False
):
    # Start with an empty Q object
    query = Q()
    
    # Add filters for program attributes
    if title is not None:
        query &= Q(title=title)
    if slug is not None:
        query &= Q(slug=slug)
    if bounty is not None:
        query &= Q(bounty=bounty)
    if disabled is not None:
        query &= Q(disabled=disabled)
    if archived is not None:
        query &= Q(archived=archived)

    # Add filters for embedded domains attributes
    if scope_type is not None:
        query &= Q(scopes__scope_type=scope_type)
    if scope is not None:
        query &= Q(scopes__scope=scope)
    if asset_value is not None:
        query &= Q(scopes__asset_value=asset_value)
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
    