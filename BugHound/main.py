#!/bin/python3

import uuid
from config import config
from database.services import upsert_hackerone_program, upsert_bugcrowd_program, upsert_intigriti_program, upsert_yeswehack_program
from fetch_programs.api import get_programs_api

conf = config()
namespace = uuid.NAMESPACE_URL

def main():
    get_programs_api()

if __name__ == '__main__':
    main()
