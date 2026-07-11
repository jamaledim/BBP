import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import config
from .get_base import get_platform_base_url
from logs import setup_logger

conf = config()
logger = setup_logger('Telegram_Notif', 'logs/telenotif.log',)

def format_change_message(change):
    status = change.get("status")
    if status == "type":
        return f"🔄 <b>Program Type Changed:</b> <i>{change.get('old_type')}</i> ➡️ <i>{change.get('new_type')}</i>"
    if status == "state":
        return f"🚦 <b>Program Status:</b> Now <i>{change.get('new_state')}</i>"
    if status == "newAsset":
        return (
            "🆕 <b>New Asset Added:</b>\n\n"
            f"🔹 <b>Type:</b> <i>{change.get('asset_type')}</i>\n"
            f"🔹 <b>Identifier:</b> <code>{change.get('asset_identifier')}</code>\n"
            f"💰 <b>Bounty Eligible:</b> <i>{change.get('asset_bounty')}</i>\n"
            f"📜 <b>Submission Eligible:</b> <i>{change.get('asset_submission')}</i>\n"
            f"⚠️ <b>Max Severity:</b> <i>{change.get('asset_max_severity')}</i>"
        )
    if status == "newProgram":
        assets = '\n'.join([asset.get("asset_identifier") for asset in change.get("list_of_assets", [])])
        update_description = (
            "🚀 <b>New Program Launched!</b>\n\n"
            f"📌 <b>Assets:</b>\n<code>{assets}</code>\n\n"
        )
        if change.get('launched_at'):
            update_description += f"🗓 <b>Launched At:</b> {change.get('launched_at').strftime('%B %d, %Y %I:%M %p')}"
        return update_description
    if status == "assetChange":
        # if change.get('field_name') == "eligible_for_submission":
        #     return (
        #         "🔧 <b>Asset Updated:</b>\n\n"
        #         f"{'Out Of Scope' if change.get('old_value') else 'In Scope'}"
        #         f"🔴 <i>{'Out Of Scope' if change.get('old_value') else 'In Scope'}</i> ➡️ 🟢 <i>{'Out Of Scope' if change.get('new_value') else 'In Scope'}</i>\n"
        #         f"🔹 <b>Asset:</b> <u>{change.get('asset_identifier')}</u>"
        #     )
        # else:
        return (
            "🔧 <b>Asset Updated:</b>\n\n"
            f"⚙️ <b>{change.get('field_name')}</b> changed\n"
            f"🔴 <i>{change.get('old_value')}</i> ➡️ 🟢 <i>{change.get('new_value')}</i>\n"
            f"🔹 <b>Asset:</b> <u>{change.get('asset_identifier')}</u>"
        )            
    return None
# # Initialize the bot with your token
# # bot = telebot.TeleBot(token=, parse_mode, buttons, parse_mode='HTML')
TOKEN = conf.get('TELEGRAM_TOKEN')
CHAT_ID = conf.get('TELEGRAM_CHAT_ID')
def send_telegram_message(data):
    program_platform = data['program_platform']
    program_url = f"{get_platform_base_url(program_platform)}/{data['program_handle']}"
    program_name = data['program_name']
    program_state = "Public" if data['public_program'] else "Private"
    program_type = data['program_type']
    program_profile_pic = data['program_profile_pic']

    telegram_changes_data = [format_change_message(change) for change in data['changes'] if format_change_message(change)]  
    if telegram_changes_data:  
        telegram_data = (
            f"📢 <b>{program_name}</b>\n"
            f"<a href='{program_profile_pic}'>🖼 Program Image</a>\n\n"
            f"🏷 <b>Type:</b> <i>{program_type}</i>\n"
            f"🔒 <b>Visibility:</b> <i>{program_state}</i>\n\n"
            "🆕 <b>Recent Updates:</b>\n"
            + '\n'.join(telegram_changes_data)
        ) 
    telegram_button = [{"text": f"🔗 View on {program_platform}", "url": program_url}]    
    bot = telebot.TeleBot(token=TOKEN, parse_mode='HTML')
    if len(telegram_button) > 0:
        markup = InlineKeyboardMarkup()
        for btn in telegram_button:
            markup.add(InlineKeyboardButton(text=btn.get('text'), url=btn.get('url')))
    
    try:
        # Send the message with the inline keyboard
        bot.send_message(chat_id=CHAT_ID, text=telegram_data, reply_markup=markup)
        logger.info(f"Telegram Notification sent to {CHAT_ID} for {program_name}")
    except Exception as e:
        logger.error(f"Unexpected Error: {e}")