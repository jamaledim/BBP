from utils import send_notification
from database.models import YESWeHackProgram, YWHScope
import uuid
from utils import compare_dict
from datetime import datetime
from logs import setup_logger

logger = setup_logger('YWH_upsert', 'logs/dbservice.log',)
namespace = uuid.NAMESPACE_URL

def upsert_yeswehack_program(program_data):
    program_id = str(uuid.uuid5(name=program_data["slug"], namespace=namespace))
    for asset in program_data["scopes"]:
        asset["scope_id"] = str(uuid.uuid5(name=asset["scope"], namespace=namespace))    
    existing_program = YESWeHackProgram.objects(program_id=program_id).first()
    data = {
        "program_name": program_data.get("title", ""),
        "program_platform": "YesWeHack",
        "program_type": "RDP" if program_data.get("bounty", False) else "VDP",
        "program_handle": f"https://yeswehack.com/programs/{program_data.get('slug', '')}",
        "program_profile_pic": program_data.get("thumbnail_url", "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTwToiI8YA0eLclDkd-vJ0xXs7bun5LdHfTrgJucvI&s"),
        "public_program": True,
        "changes": [],
    }
    if existing_program:
        if existing_program.bounty != program_data.get("bounty", False):
            data["changes"].append({
                "status": "type",
                "old_type": existing_program.bounty,
                "new_type": program_data.get("bounty", False)
            })

        # Handling changes in program's scope
        existing_program_assets = {asset.scope_id: asset for asset in existing_program.scopes}
        new_program_assets = {asset["scope_id"]: asset for asset in program_data["scopes"]}
        
        # Check for newly added assets
        newly_added_assets = [asset for asset in new_program_assets.values() if asset["scope_id"] not in existing_program_assets]
        for new_asset in newly_added_assets:
            data["changes"].append({
                "status": "newAsset",
                "asset_type": new_asset["scope_type"],
                "asset_identifier": new_asset["scope"],
                "asset_bounty": new_asset["bounty"],
                "asset_submission": True,
                "asset_max_severity": new_asset["asset_value"]
            })
        # Check for changes in existing programs    
        for asset_id, existing_asset in existing_program_assets.items():
            if asset_id in new_program_assets:
                new_asset = new_program_assets[asset_id]
                differences = compare_dict(existing_asset.json(), new_asset)

                if "values_changed" in differences:
                    for key, diff in differences["values_changed"].items():
                        field_name = key.split("['")[-1].strip("]'")  # Extract last key in nested dict
                        if field_name != "updated_at" and field_name != "created_at":
                            data["changes"].append({
                                "status": "assetChange",
                                "field_name": field_name,
                                "old_value": diff["old_value"],
                                "new_value": diff["new_value"],
                                "asset_identifier": new_asset["scope"]
                            })
        existing_program.bounty = program_data.get("bounty", False)
        existing_program.disabled = program_data.get("disabled", False)
        existing_program.archived = program_data.get("archived", False)
        existing_program.scopes = [
            YWHScope(
                scope_id=asset["scope_id"],
                scope_type=asset["scope_type"],
                scope=asset["scope"],
                asset_value=asset["asset_value"]
            )
            for asset in program_data["scopes"]
        ]
        
        existing_program.last_update = datetime.now()
        existing_program.save()
    
    else:
        program_domains = [
            YWHScope(
                scope_id=asset["scope_id"],
                scope_type=asset["scope_type"],
                scope=asset["scope"],
                asset_value=asset["asset_value"]
            )
            for asset in program_data["scopes"]
        ]
        new_program = YESWeHackProgram(
            program_id=program_id,
            title=program_data.get("title", ""),
            slug=program_data.get("slug", ""),
            bounty=program_data.get("bounty", False),
            disabled=program_data.get("disabled", False),
            archived=program_data.get("archived", False),
            scopes=program_domains,
            index_date=datetime.now()
        )
        
        new_program.save()
        
        data["changes"].append({
            "status": "newProgram",
            "list_of_assets": [
                {
                    "asset_identifier": asset["scope"],
                    "asset_bounty": asset["bounty"],
                    "asset_submission": True
                }
                for asset in program_data["scopes"]
            ],
            "launched_at": None
        })

    if data["changes"]:
        send_notification(data)
        logger.info(f"{data['program_name']} has changed.")

    return True