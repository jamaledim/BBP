from utils import send_notification, parse_timestamp
from database.models import HackeroneProgram, StructuredScopeAttributes, StructuredScope, Relationships, Attributes
from utils import compare_dict
from datetime import datetime
from logs import setup_logger

logger = setup_logger('H1_upsert', 'logs/dbservice.log',)

def upsert_hackerone_program(platform_id, program_id, attributes, relationships):
    existing_program = HackeroneProgram.objects(program_id=program_id).first()
    data = {
        "program_name": attributes["name"],
        "program_platform": "HackerOne",
        "program_type": "RDP" if attributes["offers_bounties"] else "VDP",
        "program_handle": attributes["handle"],
        "program_profile_pic": attributes.get("profile_picture") or "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTwToiI8YA0eLclDkd-vJ0xXs7bun5LdHfTrgJucvI&s",
        "public_program": True if attributes["state"] == "public_mode" else False,
        "changes": [],
    }

    if existing_program:
        # Check if program's submission state changed
        if existing_program.attributes.submission_state != attributes["submission_state"]:
            data["changes"].append({
                "status": "state",
                "old_state": existing_program.attributes.submission_state,
                "new_state": attributes["submission_state"]
            })

        # Check if program type changed (RDP or VDP)
        old_type = "RDP" if existing_program.attributes.offers_bounties else "VDP"
        new_type = "RDP" if attributes["offers_bounties"] else "VDP"
        if old_type != new_type:
            data["changes"].append({
                "status": "type",
                "old_type": old_type,
                "new_type": new_type
            })

        # Handling changes in program's scope
        existing_program_assets = {asset.id: asset for asset in existing_program.relationships.structured_scopes}
        new_program_assets = {asset["id"]: asset for asset in relationships["structured_scopes"]["data"]}

        # Check for newly added assets
        newly_added_assets = [asset for asset in new_program_assets.values() if asset["id"] not in existing_program_assets]
        for new_asset in newly_added_assets:
            data["changes"].append({
                "status": "newAsset",
                "asset_type": new_asset["attributes"]["asset_type"],
                "asset_identifier": new_asset["attributes"]["asset_identifier"],
                "asset_bounty": new_asset["attributes"]["eligible_for_bounty"],
                "asset_submission": new_asset["attributes"]["eligible_for_submission"],
                "asset_max_severity": new_asset["attributes"]["max_severity"]
            })

        # Check for changes in existing assets
        for asset_id, existing_asset in existing_program_assets.items():
            if asset_id in new_program_assets:
                new_asset = new_program_assets[asset_id]
                differences = compare_dict(existing_asset.attributes.json(), new_asset["attributes"])

                if "values_changed" in differences:
                    for key, diff in differences["values_changed"].items():
                        field_name = key.split("['")[-1].strip("]'")  # Extract last key in nested dict
                        if field_name != "updated_at" and field_name != "created_at":
                            data["changes"].append({
                                "status": "assetChange",
                                "field_name": field_name,
                                "old_value": diff["old_value"],
                                "new_value": diff["new_value"],
                                "asset_identifier": new_asset["attributes"]["asset_identifier"]
                            })

        # Update existing program
        for key, value in attributes.items():
            if key == "started_accepting_at":
                setattr(existing_program.attributes, key, parse_timestamp(value))
            else:
                setattr(existing_program.attributes, key, value)

        # Reconstruct relationships
        existing_program.relationships.structured_scopes = [
            StructuredScope(
                id=asset["id"],
                type=asset["type"],
                attributes=StructuredScopeAttributes(
                    asset_type=asset["attributes"]["asset_type"],
                    asset_identifier=asset["attributes"]["asset_identifier"],
                    eligible_for_bounty=asset["attributes"]["eligible_for_bounty"],
                    eligible_for_submission=asset["attributes"]["eligible_for_submission"],
                    max_severity=asset["attributes"]["max_severity"],
                    created_at=parse_timestamp(asset["attributes"]["created_at"]),
                    updated_at=parse_timestamp(asset["attributes"]["updated_at"])
                )
            )
            for asset in relationships["structured_scopes"]["data"]
        ]

        existing_program.last_update = datetime.now()
        existing_program.save()

    else:
        # Create new program
        program_attributes = Attributes(
            handle=attributes["handle"],
            name=attributes["name"],
            currency=attributes["currency"],
            profile_picture=attributes["profile_picture"],
            submission_state=attributes["submission_state"],
            triage_active=attributes["triage_active"],
            state=attributes["state"],
            started_accepting_at=parse_timestamp(attributes["started_accepting_at"]),
            offers_bounties=attributes["offers_bounties"],
            open_scope=attributes["open_scope"]
        )

        structured_scopes_list = [
            StructuredScope(
                id=asset["id"],
                type=asset["type"],
                attributes=StructuredScopeAttributes(
                    asset_type=asset["attributes"]["asset_type"],
                    asset_identifier=asset["attributes"]["asset_identifier"],
                    eligible_for_bounty=asset["attributes"]["eligible_for_bounty"],
                    eligible_for_submission=asset["attributes"]["eligible_for_submission"],
                    max_severity=asset["attributes"]["max_severity"],
                    created_at=parse_timestamp(asset["attributes"]["created_at"]),
                    updated_at=parse_timestamp(asset["attributes"]["updated_at"])
                )
            )
            for asset in relationships["structured_scopes"]["data"]
        ]

        program_relationships = Relationships(structured_scopes=structured_scopes_list)
        new_program = HackeroneProgram(
            hackerone_id=platform_id,
            program_id=program_id,
            attributes=program_attributes,
            relationships=program_relationships,
            index_date=datetime.now()
        )
        new_program.save()

        data["changes"].append({
            "status": "newProgram",
            "list_of_assets": [
                {
                    "asset_identifier": asset["attributes"]["asset_identifier"],
                    "asset_bounty": asset["attributes"]["eligible_for_bounty"],
                    "asset_submission": asset["attributes"]["eligible_for_submission"]
                }
                for asset in relationships["structured_scopes"]["data"]
            ],
            "launched_at": parse_timestamp(attributes["started_accepting_at"])
        })

    if data["changes"]:
        send_notification(data)
        logger.info(f"{data['program_name']} has changed.")

    return True
