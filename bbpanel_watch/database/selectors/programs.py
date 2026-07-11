from bbpanel_watch.database.models import Programs


def get_all_programs(count=False):
    programs = Programs.objects().all()
    if count:
        return programs.count()
    
    return programs


def delete_prg(program_name):
    return Programs.objects(program_name=program_name).delete()


def get_program_by_scope(domain):
    return Programs.objects(scopes=domain).first()

def get_program_by_name(program_name):
    return Programs.objects(program_name=program_name).first()

def get_unsynced_programs(count=False, new=False):
    programs = Programs.objects(isNew=new).all()
    if count:
        return programs.count()
    
    return programs

def get_program_by_id(program_id):
    return Programs.objects(program_id=program_id).first()