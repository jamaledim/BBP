from mongoengine import connect
from config import config
from mongoengine.connection import get_db

def init_db():

    db_config = config()
    connect(
        db=db_config.get("DB_NAME"),
        host=db_config.get("DB_HOST"),
        port=int(db_config.get("DB_PORT", 27019))
    )
    print("connected")
    db=get_db()
    # db.drop_database('bughound')
    # collection = db["intigriti_program"]
    # db.drop_collection(collection)
    # print(db.list_collection_names())
    # print(list(collection.find())[0])