from mongoengine import Document, EmbeddedDocument, StringField, BooleanField, DateTimeField, EmbeddedDocumentField, ListField
from datetime import datetime

class StructuredScopeAttributes(EmbeddedDocument):
    asset_type = StringField(required=True)
    asset_identifier = StringField(required=True)
    eligible_for_bounty = BooleanField(required=True)
    eligible_for_submission = BooleanField(required=True)
    max_severity = StringField()
    created_at = DateTimeField()
    updated_at = DateTimeField()

    def json(self):
        return {
            "asset_type": self.asset_type,
            "asset_identifier": self.asset_identifier,
            "eligible_for_bounty": self.eligible_for_bounty,
            "eligible_for_submission": self.eligible_for_submission,
            "max_severity": self.max_severity,
            "created_at": str(self.created_at),
            "updated_at": str(self.updated_at),
        }

class StructuredScope(EmbeddedDocument):
    id = StringField(required=True)
    type = StringField(required=True)
    attributes = EmbeddedDocumentField(StructuredScopeAttributes, required=True)


class Relationships(EmbeddedDocument):
    structured_scopes = ListField(EmbeddedDocumentField(StructuredScope))


class Attributes(EmbeddedDocument):
    handle = StringField(required=True)
    name = StringField(required=True)
    currency = StringField(required=True)
    profile_picture = StringField()
    submission_state = StringField()
    triage_active = BooleanField()
    state = StringField()
    started_accepting_at = DateTimeField()
    offers_bounties = BooleanField()
    open_scope = BooleanField()
    

class HackeroneProgram(Document):
    hackerone_id = StringField()
    program_id = StringField(primary_key=True)
    attributes = EmbeddedDocumentField(Attributes, required=True)
    relationships = EmbeddedDocumentField(Relationships, required=True)
    index_date= DateTimeField(default=datetime.now())
    last_update= DateTimeField(default=datetime.now())
    meta = {
        "collection": "hackerone_program",
        "strict": False,
        "indexes" : [
            {
                "fields" : ["program_id", "last_update"],
                "unique" : True
            }
        ]
    }
