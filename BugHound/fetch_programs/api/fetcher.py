import os
import sys
import concurrent.futures
import uuid
from . import Programs, HackerOneAPI, BugcrowdAPI, IntigritiAPI, YesWeHackAPI

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config import config
from logs import setup_logger
from database.services import upsert_hackerone_program, upsert_bugcrowd_program, upsert_intigriti_program, upsert_yeswehack_program

conf = config()
logger = setup_logger("APIFetch", "logs/apifetch.log")
namespace = uuid.NAMESPACE_URL

def get_programs_api():

    # Retrieve API credentials from environment variables
    hackerone_username = conf.get("HACKERONE_USERNAME")
    hackerone_token = conf.get("HACKERONE_TOKEN")
    intigriti_token = conf.get("INTIGRITI_TOKEN")
    # # Validate and exit if credentials are missing
    if conf.get("WATCH_HACKERONE") in ["true", "t", "1"] and not all([hackerone_username, hackerone_token]):
        raise SystemExit('Please provide Hackerone API credentials.')
    if conf.get("WATCH_INTIGRITI") in ["true", "t", "1"] and not intigriti_token:
        raise SystemExit("Please provide Intigriti token.")

    # # Initialize API instances
    hackerone_api = HackerOneAPI(username=hackerone_username, token=hackerone_token)
    intigriti_api = IntigritiAPI(intigriti_token)
    bugcrowd_api  = BugcrowdAPI()
    yeswehack_api = YesWeHackAPI()

    # # Initialize Programs instances for each platform
    programs_hackerone = Programs(api=hackerone_api)
    programs_intigriti = Programs(api=intigriti_api)
    programs_bugcrowd  = Programs(api=bugcrowd_api)
    programs_yeswehack = Programs(api=yeswehack_api)

    # # Gather program information from multiple platforms sequentially
    futures = {}
    with concurrent.futures.ThreadPoolExecutor() as executor:
        if conf.get("WATCH_HACKERONE").lower() in ["true", "t", "1"]:
            futures["HackerOne"] = executor.submit(programs_hackerone.get_hackerone_programs)
        if conf.get("WATCH_BUGCROWD").lower() in ["true", "t", "1"]:
            futures["BugCrowd"] = executor.submit(programs_bugcrowd.get_bugcrowd_programs)
        if conf.get("WATCH_INTIGRITI").lower() in ["true", "t", "1"]:
            futures["Intigriti"] = executor.submit(programs_intigriti.get_intigriti_programs)
        if conf.get("WATCH_YESWEHACK").lower() in ["true", "t", "1"]:
            futures["YesWeHack"] = executor.submit(programs_yeswehack.get_yeswehack_programs)

    # # Surface exceptions raised inside the worker threads. The executor
    # # swallows them otherwise, leaving partially crawled results behind.
    crawl_errors = []
    for platform, future in futures.items():
        exc = future.exception()
        if exc:
            crawl_errors.append(f"{platform}: {exc}")
            logger.error(f"Error crawling {platform} programs: {exc}")

    if crawl_errors:
        logger.warning(f"Programs crawled with errors: {'; '.join(crawl_errors)}")
    else:
        logger.info(f"Programs crawled successfully.")

    # Collect the programs that could not be crawled so the caller can report
    # them. A skipped program keeps its previously stored data untouched.
    skipped = []
    for platform, programs in [
        ("HackerOne", programs_hackerone),
        ("BugCrowd", programs_bugcrowd),
        ("Intigriti", programs_intigriti),
        ("YesWeHack", programs_yeswehack),
    ]:
        for entry in programs.skipped:
            skipped.append({"platform": platform, **entry})

    if skipped:
        logger.warning(f"Skipped {len(skipped)} program(s): {', '.join(s['platform'] + ':' + s['handle'] for s in skipped)}")

    # update HackerOne programs
    if programs_hackerone.results:
        for program in programs_hackerone.results:
            try:
                program_id = str(uuid.uuid5(name=program["id"], namespace=namespace))
                hackerone_id = program["id"]
                relationships = program.get("relationships")
                attributes = program.get("attributes")
                if not relationships or not attributes:
                    logger.error(f"Skipping program {program.get('id', 'unknown')}: incomplete data")
                    continue
                upsert_hackerone_program(program_id=program_id, platform_id=hackerone_id, relationships=relationships, attributes=attributes)
            except Exception as e:
                logger.error(f"Error processing program {program.get('id', 'unknown')}: {e}")
    # update BugCrowd programs
    if programs_bugcrowd.results:
        # A program can appear in both the bug_bounty and vdp engagement lists.
        # Deduplicate by briefUrl, preferring the bug-bounty (rdp) classification so
        # real bounty programs are not mislabeled as VDP.
        bugcrowd_seen = {}
        for program in programs_bugcrowd.results:
            key = program.get("briefUrl")
            if key not in bugcrowd_seen or program.get("category") == "rdp":
                bugcrowd_seen[key] = program
        for program in bugcrowd_seen.values():
            program_id = str(uuid.uuid5(name=program["briefUrl"], namespace=namespace))
            try:
                upsert_bugcrowd_program(program_id=program_id, program_data=program)
            except Exception as e:
                logger.error(f"Error processing program {program.get('name', 'unknown')}: {e}")
            
    # update Intigriti programs
    if programs_intigriti.results:
        for program in programs_intigriti.results:
            try:
                upsert_intigriti_program(program_data=program)
                logger.info(f"Processed program: {program['name']}")
            except Exception as e:
                logger.error(f"Error processing program {program.get('name', 'unknown')}: {e}")
    
    # update YesWeHack programs
    if programs_yeswehack.results:
        for program in programs_yeswehack.results:
            try:
                upsert_yeswehack_program(program_data=program)
                logger.info(f"Processed program: {program['title']}")
            except Exception as e:
                logger.error(f"Error processing program {program.get('title', 'unknown')}: {e}")

    return {
        "errors": crawl_errors,
        "skipped": skipped,
        "counts": {
            "HackerOne": len(programs_hackerone.results),
            "BugCrowd": len(programs_bugcrowd.results),
            "Intigriti": len(programs_intigriti.results),
            "YesWeHack": len(programs_yeswehack.results),
        },
    }