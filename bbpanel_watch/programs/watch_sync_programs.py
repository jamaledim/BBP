#!/usr/bin/env python3
import os, json, sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.models import Programs
from bbpanel_watch.config import config


def load_and_sync_programs():
    programs = Programs.objects(isNew=True)  # Only get unsynced programs
    for program in programs:
        print(f"Syncing program: {program.program_name}")
        
        # Do whatever you need to "sync" the program
        # (like displaying, scheduling, etc.)

        # After syncing, mark as not new
        program.isNew = False
        program.save()

    print(f"Synced {programs.count()} programs.")


if __name__ == "__main__":
    load_and_sync_programs()
