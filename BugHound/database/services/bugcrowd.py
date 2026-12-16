from utils import send_notification
from database.models import BugcrowdProgram, Scope, Target
from datetime import datetime
from logs import setup_logger

logger = setup_logger('BC_upsert', 'logs/dbservice.log',)

def upsert_bugcrowd_program(program_id, program_data):
    existing_program = BugcrowdProgram.objects(program_id=program_id).first()
    data = {
        "program_name": program_data["name"],
        "program_platform": "Bugcrowd",
        "program_handle": program_data["briefUrl"],
        "program_profile_pic": program_data.get("logoUrl"),
        "program_type": "VDP" if program_data.get("category", "vdp") == "vdp" else "RDP",
        "public_program": True,
        "changes": [],
    }
    if existing_program:                                
        # Check if program's access status changed
        if existing_program.accessStatus != program_data["accessStatus"]:
            data["changes"].append({
                "status": "state",
                "old_status": existing_program.accessStatus,
                "new_status": program_data["accessStatus"]
            })
        
        # if existing_program.category.lower() != program_data["category"].lower():
        #     data["changes"].append({
        #         "status": "type",
        #         "old_type": existing_program.category,
        #         "new_type": existing_program.category
        #     })
        
        # Handling changes in program's target groups
        existing_inscope_targets = {
            t.asset_id: t for tg in existing_program.target_groups for t in tg.targets 
            if getattr(tg, "inScope", getattr(tg, "in_scope", False))
        }
        existing_oos_targets = {
            t.asset_id: t for tg in existing_program.target_groups for t in tg.targets 
            if not getattr(tg, "inScope", getattr(tg, "in_scope", False))
        }
        new_inscope_targets = {}
        new_oos_targets = {}
        if program_data.get("target_groups"):
            new_inscope_targets = {
                target["id"]: target
                for group in program_data.get("target_groups", [])
                for target in group.get("targets", [])
                if group.get("inScope", False)
            }
            new_oos_targets = {
                target["id"]: target
                for group in program_data.get("target_groups", [])
                for target in group.get("targets", [])
                if not group.get("inScope", True)
            }

        # Check for newly added inscope targets
        newly_added_inscope_targets = [
            t for t in new_inscope_targets.values()
            if t["id"] not in existing_inscope_targets and t["id"] not in existing_oos_targets
            ]
        # Check for newly added oos targets
        newly_added_oos_targets = [
            t for t in new_oos_targets.values()
            if t["id"] not in existing_inscope_targets and t["id"] not in existing_oos_targets
        ]
    
        for new_target in newly_added_inscope_targets:
            data["changes"].append({
                "status": "newAsset",
                "asset_bounty": True,
                "asset_submission": True,
                "asset_max_severity": "critical",
                "target_id": new_target["id"],
                "asset_identifier": new_target["uri"] or new_target["ipAddress"] or None,
                "asset_type": new_target["category"]
            })
        for new_target in newly_added_oos_targets:
            data["changes"].append({
                "status": "newAsset",
                "asset_bounty": False,
                "asset_submission": False,
                "asset_max_severity": None,
                "target_id": new_target["id"],
                "asset_identifier": new_target["uri"] or new_target["ipAddress"] or None,
                "asset_type": new_target["category"]
            })

        # Check if a target changed to oos
        for target_id in existing_inscope_targets:
            if target_id in new_oos_targets:
                data["changes"].append({
                    "status": "assetChange",
                    "field_name": "eligible_for_bounty",
                    "old_value": True,
                    "new_value": False
                })
        for target_id in existing_oos_targets:
            if target_id in new_inscope_targets:
                data["changes"].append({
                    "status": "assetChange",
                    "field_name": "eligble_for_bounty",
                    "old_value": False,
                    "new_value": True
                })

        # Update existing program
        existing_program.status = program_data.get('status')
        existing_program.accessStatus = program_data.get("accessStatus")
        existing_program.category = program_data.get("category", "Unknown")
        if program_data.get("target_groups"):
            existing_program.target_groups = [
                Scope(
                    group_id=group["id"],
                    inScope=group.get("inScope", False),
                    targets=[
                        Target(
                            asset_id=target["id"],
                            uri=target["uri"],
                            name=target.get("name"),
                            category=target.get("category"),
                            ipAddress=target.get("ipAddress", None)
                        ) for target in group.get("targets", [])
                    ]
                ) for group in program_data.get("target_groups", [])
            ]
        existing_program.last_update = datetime.now()
        existing_program.save()
    
    else:
        new_program_tg = [
                Scope(
                    group_id=group["id"],
                    inScope=group.get("inScope", False),
                    targets=[
                        Target(
                            asset_id=target["id"],
                            uri=target["uri"],
                            name=target.get("name"),
                            category=target.get("category"),
                            ipAddress=target.get("ipAddress", None)
                        ) for target in group.get("targets", [])
                    ]
                ) for group in program_data.get("target_groups", [])
            ] if program_data.get('status') != "paused" else []
        # Create new program
        new_program = BugcrowdProgram(
            program_id=program_id,
            name=program_data["name"],
            briefUrl=program_data["briefUrl"],
            logoUrl=program_data.get("logoUrl", ""),
            accessStatus=program_data["accessStatus"],
            category=program_data.get("category", "Unknown"),
            target_groups=new_program_tg,
            status=program_data.get("status"),
            index_date=datetime.now()
        )
        new_program.save()
        
        if program_data.get("target_groups"):

            data["changes"].append({
                "status": "newProgram",
                "list_of_targets": [
                    {
                        "asset_identifier": target["uri"] or target["ipAddress"] or None,
                        "asset_submission": group.get("inScope", False) or group.get("in_scope", False),
                        "asset_bounty": group.get("inScope", False) or group.get("in_scope", False)
                    }
                    for group in program_data.get("target_groups", [])
                    for target in group.get("targets", [])
                ],
                "launched_at": None
            })
        

    if data["changes"]:
        send_notification(data)
        logger.info(f"{data['program_name']} has changed.")

    return True
