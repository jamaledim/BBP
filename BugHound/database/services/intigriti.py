from utils import send_notification
from database.models import IntigritiProgram, Domain
from utils import compare_dict
from datetime import datetime
from logs import setup_logger

logger = setup_logger('II_upsert', 'logs/dbservice.log',)

def upsert_intigriti_program(program_data):
    existing_program = IntigritiProgram.objects(program_id=program_data["id"]).first()
    data = {
        "program_name": program_data["name"],
        "program_platform": "Intigriti",
        "program_type": "RDP" if program_data["maxBounty"]["value"] > 0 else "VDP",
        "program_handle": program_data["handle"],
        "program_profile_pic": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTwToiI8YA0eLclDkd-vJ0xXs7bun5LdHfTrgJucvI&s",
        "public_program": True if program_data["confidentialityLevel"]["id"] == 4 else False,
        "changes": [],
    }
    if existing_program:
        
        if float(existing_program.maxBounty) == 0 and float(existing_program.maxBounty) != program_data["maxBounty"]["value"]:
            data["changes"].append({
                "status": "type",
                "old_type": "VDP",
                "new_type": "RDP"
            })
        elif program_data["maxBounty"]["value"] == 0 and program_data["maxBounty"]["value"] != float(existing_program.maxBounty):
            data["changes"].append({
                "status": "type",
                "old_type": "RDP",
                "new_type": "VDP"
            })
        if existing_program.status != program_data["status"]["value"]:
            data["changes"].append({
                "status": "state",
                "old_state": existing_program.status,
                "new_state": program_data["status"]["value"]
            })        


        # Handling changes in program's scope
        existing_program_assets = {asset.asset_id: asset for asset in existing_program.domains}
        new_program_assets = {asset["id"]: asset for asset in program_data["domains"]}
        
        # Check for newly added assets
        newly_added_assets = [asset for asset in new_program_assets.values() if asset["id"] not in existing_program_assets]
        for new_asset in newly_added_assets:
            data["changes"].append({
                "status": "newAsset",
                "asset_type": new_asset["type"],
                "asset_identifier": new_asset["endpoint"],
                "asset_bounty": False if int(new_asset["tier"]["id"]) == 1 else True,
                "asset_submission": False if int(new_asset["tier"]["id"]) == 1 else True,
                "asset_max_severity": None
            })
            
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
                                "asset_identifier": new_asset["endpoint"]
                            })
        existing_program.maxBounty = str(program_data["maxBounty"]["value"])
        existing_program.confidentialityLevel = program_data["confidentialityLevel"]["value"]
        existing_program.status = program_data["status"]["value"]
        existing_program.domains = [
            Domain(
                asset_id=asset["id"],
                type=asset["type"]["value"],
                endpoint=asset["endpoint"],
                tier=asset["tier"]["value"]
            )
            for asset in program_data["domains"]
        ]
        
        existing_program.last_update = datetime.now()
        existing_program.save()
    
    else:
        program_domains = [
            Domain(
                asset_id=asset["id"],
                type=asset["type"]["value"],
                endpoint=asset["endpoint"],
                tier=asset["tier"]["value"]
            )
            for asset in program_data["domains"]
        ]
        new_program = IntigritiProgram(
            program_id=program_data["id"],
            program_url=program_data["webLinks"]["detail"],
            name=program_data["name"],
            maxBounty=str(program_data["maxBounty"]["value"]),
            confidentialityLevel=program_data["confidentialityLevel"]["value"],
            status=program_data["status"]["value"],
            domains=program_domains,
            index_date=datetime.now()
        )
        
        new_program.save()
        
        data["changes"].append({
            "status": "newProgram",
            "list_of_assets": [
                {
                    "asset_identifier": asset["endpoint"],
                    "asset_bounty": False if int(asset["tier"]["id"]) == 1 else True,
                    "asset_submission": False if int(asset["tier"]["id"]) == 1 else True
                }
                for asset in program_data["domains"]
            ],
            "launched_at": None
        })

    if data["changes"]:
        send_notification(data)
        logger.info(f"{data['program_name']} has changed.")

    return True