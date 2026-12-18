from mongoengine import Document, EmbeddedDocument, StringField, BooleanField, DateTimeField, EmbeddedDocumentField, ListField
from datetime import datetime

class Target(EmbeddedDocument):
    asset_id = StringField(required=True)
    uri = StringField(default=None)
    name = StringField(required=True)
    category = StringField(required=True)
    ipAddress = StringField(default=None)
    sortOrder = StringField(default=None)
    recentChangeFlags = StringField(default=None)
    description = StringField(default=None)
    tags = StringField(default=None)
    engagementBriefTargetGroupTarget = StringField(default=None)

    meta = {"strict": False}


class Scope(EmbeddedDocument):
    group_id = StringField(required=True)
    inScope = BooleanField(required=True)
    targets = ListField(EmbeddedDocumentField(Target),default=[])

    meta = {"strict": False}


class BugcrowdProgram(Document):
    name = StringField(required=True)
    program_id = StringField(required=True)
    briefUrl = StringField(required=True)
    logoUrl = StringField(required=True)
    accessStatus = StringField(required=True)
    category = StringField(required=True)
    target_groups = ListField(EmbeddedDocumentField(Scope), default=[])
    status = StringField(default=None)
    index_date= DateTimeField(default=datetime.now())
    last_update= DateTimeField(default=datetime.now())
    meta = {
        "collection": "bugcrowd_program",
        "strict": False,
        "indexes" : [
            {
                "fields" : ["program_id", "last_update"],
                "unique" : True
            }
        ]
    }    
