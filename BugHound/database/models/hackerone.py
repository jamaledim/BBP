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

    def json(self):
        return {
            "id" : self.id,
            "type": self.type,
            "attributes": self.attributes.json()
        }

class Relationships(EmbeddedDocument):
    structured_scopes = ListField(EmbeddedDocumentField(StructuredScope))

    def json(self):
        return {
            "structured_scopes": {
                "data": [scope.json() for scope in self.structured_scopes]
            }
        }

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
    
    def json(self):
        return {
            "handle": self.handle,
            "name": self.name,
            "currency": self.currency,
            "profile_picture": self.profile_picture,
            "submission_state": self.submission_state,
            "triage_active": self.triage_active,
            "state": self.state,
            "started_accepting_at": str(self.started_accepting_at),
            "offers_bounties": self.offers_bounties,
            "open_scope": self.open_scope
        }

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

    def json(self):
        return {
            "hackerone_id" : self.hackerone_id,
            "program_id": self.program_id,
            "attributes": self.attributes.json(),
            "relationships": self.relationships.json(),
            "index_date": str(self.index_date),
            "last_update":  str(self.last_update)
        }
