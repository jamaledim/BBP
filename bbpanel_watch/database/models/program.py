from mongoengine import Document, StringField, DateTimeField, DictField, ListField, BooleanField, UUIDField
from datetime import datetime
import uuid

class Programs(Document):
    program_id = UUIDField(primary_key=True, binary=False, default=uuid.uuid4)
    program_name = StringField(required=True)
    created_date = DateTimeField(default=datetime.now)
    config = DictField()
    scopes = ListField(StringField(), default=[])
    ooscopes = ListField(StringField(), default=[])
    isNew = BooleanField(default=True) 
    url = DictField()
    
    meta = {"indexes": [{"fields": ["program_name"], "unique": True}]}

    def json(self):
        return {
            "program_id": str(self.program_id),
            "program_name": self.program_name,
            "url": self.url or {},
            "created_date": (
                self.created_date.isoformat() if self.created_date else None
            ),
            "config": self.config or {},
            "scopes": self.scopes or [],
            "ooscopes": self.ooscopes or [],
            "isNew": self.isNew
        }
