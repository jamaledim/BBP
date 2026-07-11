import json
from utils import send_telegram_message
from database.selectors.bugcrowd import retrieve_bugcrowd_programs

# dat = {
#         "program_name": "test",
#         "program_platform": "Bugcrowd",
#         "program_handle": "https://test.com",
#         "program_profile_pic": "http://x.com/x",
#         "program_type": "VDP",
#         "public_program": True,
#         "changes": [
#                 {
#                     "status": "state",
#                     "old_status": "public",
#                     "new_status": "private"
#                 }
#             ],
#     }
# send_telegram_message(dat)

x = retrieve_bugcrowd_programs(name="Brazzers Managed Bug Bounty Program")

z = [y.json().get('target_groups') for y in x]

print(z)