from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Requirement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    raw_text = db.Column(db.Text, nullable=False)
    parsed_json = db.Column(db.Text)  # store JSON string
    diagram_url = db.Column(db.Text)
    plantuml_code = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'raw_text': self.raw_text,
            'parsed_json': self.parsed_json,
            'diagram_url': self.diagram_url,
            'plantuml_code': self.plantuml_code,
            'created_at': self.created_at.isoformat(),
        }
