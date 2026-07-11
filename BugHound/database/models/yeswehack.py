from mongoengine import Document, EmbeddedDocument, StringField, DateTimeField, EmbeddedDocumentField, ListField, BooleanField
from datetime import datetime

class YWHScope(EmbeddedDocument):
    scope_id = StringField()
    scope = StringField()
    scope_type = StringField()
    asset_value = StringField()
    
    def json(self):
        return {
            "scope_id": self.scope_id,
            "scope": self.scope,
            "scope_type": self.scope_type,
            "asset_value": self.asset_value
        }

class YESWeHackProgram(Document):
    program_id = StringField(required=True)
    title = StringField()
    slug = StringField(required=True)
    bounty = BooleanField(default=False)
    disabled = BooleanField(default=False)
    archived = BooleanField(default=False)
    tumbnail_url = StringField()
    index_date = DateTimeField(default=datetime.now())
    last_update = DateTimeField(default=datetime.now())
    scopes = ListField(EmbeddedDocumentField(YWHScope), default = [])
    meta = {
        "collection": "yeswehack_program",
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
            "title": self.title,
            "slug": self.slug,
            "bounty": self.bounty,
            "disabled": self.disabled,
            "archived": self.archived,
            "tumbnail_url": self.tumbnail_url,
            "index_date": self.index_date,
            "last_update": self.last_update,
            "scopes": self.scopes
        }
    
    