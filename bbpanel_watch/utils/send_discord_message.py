from discord_webhook import DiscordWebhook, DiscordEmbed


def _get_webhook_url():
    try:
        from django_app.apps.controlpanel.models import GlobalSetting
        url = GlobalSetting.get("scan_discord_webhook_url")
        if url:
            return url
    except Exception:
        pass
    return ""


def send_discord_message(message, isNew=False):
    if isNew:
        return

    webhook_url = _get_webhook_url()
    if not webhook_url:
        return

    webhook = DiscordWebhook(url=webhook_url, rate_limit_retry=True)

    embed = DiscordEmbed(title=message.get('title', ''), color="199236")
    embed.set_author(
        name=message.get('program', ''),
        url=message.get('url', ''),
        icon_url=message.get('icon', ''),
    )
    embed.set_timestamp()

    embed.add_embed_field(name="Asset", value=message.get('asset', ''), inline=False)

    if message.get('sender') == 'http' and 'change' in message:
        embed.add_embed_field(name="Change Details", value=message['change'], inline=False)

    if message.get('sender') == 'nuclei':
        embed.add_embed_field(name="URL", value=message.get('url', ''))
        if message.get("severity"):
            embed.add_embed_field(name="Severity", value=message["severity"])
        if message.get("impact"):
            embed.add_embed_field(name="Impact", value=message["impact"])
        if message.get("cvss-score"):
            embed.add_embed_field(name="CVSS Score", value=message["cvss-score"])
        if message.get("cvss-metrics"):
            embed.add_embed_field(name="CVSS Metrics", value=message["cvss-metrics"])

    webhook.add_embed(embed)
    response = webhook.execute()

    if response.status_code not in (200, 204):
        print(f"Discord send failed. Status: {response.status_code}")
