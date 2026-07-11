from mongoengine import Document, EmbeddedDocument, StringField, DateTimeField, EmbeddedDocumentField, ListField
from datetime import datetime

class Domain(EmbeddedDocument):
    asset_id = StringField(required=True)
    type = StringField(required=True)
    endpoint = StringField(default=None)
    tier = StringField(default=None)
    
    def json(self):
        return {
            "id": self.asset_id,
            "type": self.type,
            "endpoint": self.endpoint,
            "tier": self.tier
        }

class IntigritiProgram(Document):
    program_id = StringField(required=True)
    program_url = StringField(required=True)
    name = StringField(required=True)
    maxBounty = StringField(required=True)
    confidentialityLevel = StringField(required=True)
    status = StringField(required=True)
    domains = ListField(EmbeddedDocumentField(Domain), default=[])
    index_date = DateTimeField(default=datetime.now())
    last_update = DateTimeField(default=datetime.now())
    meta = {
        "collection": "intigriti_program",
        "strict": False,
        "indexes" : [
            {
                "fields" : ["program_id", "last_update"],
                "unique" : True
            }
        ]
    }
    
    def json(self):
        return {
            "program_id": self.program_id,
            "handle": self.handle,
            "name": self.name,
            "maxBounty": self.maxBounty,
            "confidentialityLevel": self.confidentialityLevel,
            "status": self.status,
            "domains": self.domains,
            "index_date": self.index_date,
            "last_update": self.last_update,
        }