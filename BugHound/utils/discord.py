from discord_webhook import DiscordWebhook, DiscordEmbed
from config import config
from urllib.parse import urlparse
from .get_base import get_platform_base_url


def build_program_url(platform, handle):
    if not handle:
        return ""
    # Some platforms (Bugcrowd, YesWeHack) already provide a full URL as the handle.
    if urlparse(handle).scheme in ("http", "https"):
        return handle
    base = get_platform_base_url(platform)
    if not base:
        return handle
    return f"{base}/{handle}"


def send_discord_message(data):
    webhook_url = config().get("DISCORD_WEBHOOK")
    if not webhook_url:
        return

    program_name = data.get("program_name", "Unknown")
    platform = data.get("program_platform", "Unknown")
    program_type = data.get("program_type", "?")
    program_url = build_program_url(platform, data.get("program_handle", ""))
    program_logo = data.get("program_profile_pic") or ""

    for change in data.get("changes", []):
        status = change.get("status")
        if status == "newProgram":
            assets = change.get("list_of_assets", [])
            asset_preview = "\n".join(a.get("asset_identifier", "?") for a in assets[:10])
            if len(assets) > 10:
                asset_preview += f"\n... and {len(assets) - 10} more"
            desc = f"**New program launched** ({program_type})\n{asset_preview}"
        elif status == "newAsset":
            desc = (
                f"**New asset added**\n"
                f"Type: {change.get('asset_type', '?')}\n"
                f"Identifier: `{change.get('asset_identifier', '?')}`\n"
                f"Bounty: {'Yes' if change.get('asset_bounty') else 'No'}"
            )
        elif status == "assetChange":
            field = change.get("field_name", "?")
            old = change.get("old_value", "?")
            new = change.get("new_value", "?")
            desc = f"**Asset updated** — `{change.get('asset_identifier', '?')}`\n{field}: ~~{old}~~ → {new}"
        elif status == "state":
            desc = f"**State changed**: {change.get('old_state', '?')} → {change.get('new_state', '?')}"
        elif status == "type":
            desc = f"**Type changed**: {change.get('old_type', '?')} → {change.get('new_type', '?')}"
        else:
            desc = str(change)

        embed = DiscordEmbed(
            title=f"[{platform}] {program_name}",
            description=desc,
            color="199236",
        )
        if program_logo:
            embed.set_thumbnail(url=program_logo)
        embed.set_timestamp()
        embed.add_embed_field(name="Platform", value=platform, inline=True)
        embed.add_embed_field(name="Type", value=program_type, inline=True)
        embed.add_embed_field(name="URL", value=program_url, inline=False)

        webhook = DiscordWebhook(url=webhook_url, rate_limit_retry=True)
        webhook.add_embed(embed)
        response = webhook.execute()

        if response.status_code not in (200, 204):
            print(f"Failed to send Discord message. Status code: {response.status_code}")
