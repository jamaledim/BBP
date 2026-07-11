from database.models import HackeroneProgram
from mongoengine.queryset.visitor import Q
from datetime import datetime, timedelta

def retrieve_single_hackerone_program(program_id):
    return HackeroneProgram.objects(program_id=program_id).first()

def retrieve_hackerone_programs(
    name=None,
    handle=None,
    submission_state=None,
    state=None,
    offers_bounties=None,
    asset_type=None,
    asset_identifier=None,
    eligible_for_bounty=False,
    eligible_for_submission=False,
    max_severity=None,
    recently_changed=False,
):
    # Start with an empty Q object
    query = Q()
    
    # Add filters for top-level attributes
    if name is not None:
        query &= Q(attributes__name=name)
    if handle is not None:
        query &= Q(attributes__handle=handle)
    if submission_state is not None:
        query &= Q(attributes__submission_state=submission_state)
    if state is not None:
        query &= Q(attributes__state=state)
    if offers_bounties is not None:
        query &= Q(attributes__offers_bounties=offers_bounties)

    # Add filters for embedded structured scopes
    if asset_type is not None:
        query &= Q(relationships__structured_scopes__attributes__asset_type=asset_type)
    if asset_identifier is not None:
        query &= Q(relationships__structured_scopes__attributes__asset_identifier=asset_identifier)
    if eligible_for_bounty is not None:
        query &= Q(relationships__structured_scopes__attributes__eligible_for_bounty=eligible_for_bounty)
    if eligible_for_submission is not None:
        query &= Q(relationships__structured_scopes__attributes__eligible_for_submission=eligible_for_submission)
    if max_severity is not None:
        query &= Q(relationships__structured_scopes__attributes__max_severity=max_severity)
    # Execute the query
    results = HackeroneProgram.objects(query)
    if recently_changed:
        twelve_hours_ago = datetime.now() - timedelta(hours=12)
        results = HackeroneProgram.objects(last_update__gt=twelve_hours_ago)
    return results

def retrieve_changed_in_hours(hours=24):

    cutoff_date = datetime.now() - timedelta(hours=hours)
    results = HackeroneProgram.objects(last_update__lt=cutoff_date)

    return results 
    