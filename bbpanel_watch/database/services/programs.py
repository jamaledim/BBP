from bbpanel_watch.database.models import Programs
from bbpanel_watch.utils import current_time
from datetime import datetime

def upsert_program(program_name, scopes, ooscopes, config, url):
    program = Programs.objects(program_name=program_name.lower()).first()

    if program:
        program.config = config
        program.scopes = scopes
        program.ooscopes = ooscopes
        program.url = url
        program.isNew = False
        program.save()
        print(f"[{current_time()}] Updated program: {program.program_name}")
        return True
    else:
        new_program = Programs(
            program_name=program_name.lower(),
            url=url,
            created_date=datetime.now(),
            config=config,
            scopes=scopes,
            ooscopes=ooscopes
        )
        new_program.save()
        print(f"[{current_time()}] Inserted new program: {new_program.program_name}")
        return True
