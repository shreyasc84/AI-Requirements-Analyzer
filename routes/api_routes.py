from flask import Blueprint, request, jsonify
import json
from models.database import db, Requirement
from utils.langchain_utils import process_requirements, generate_plantuml
from utils.plantuml_utils import get_plantuml_url, save_plantuml

api_routes = Blueprint('api', __name__)

@api_routes.route('/api/requirements', methods=['POST'])
def process_requirements_endpoint():
    data = request.get_json() or {}
    text = data.get('text')
    if not text:
        return jsonify({'error': 'Missing "text" in request body'}), 400

    # Call LangChain/Gemini integration
    parsed = process_requirements(text)
    
    # Parse the JSON response
    try:
        parsed_data = json.loads(parsed) if isinstance(parsed, str) else parsed
    except:
        parsed_data = {}
    
    # Generate PlantUML diagram if we have valid data
    diagram_url = None
    plantuml_code = None
    if parsed_data and not parsed_data.get('error'):
        try:
            plantuml_code = generate_plantuml(parsed_data)
            save_plantuml(plantuml_code, f'requirement_{hash(text) % 100000}')
            diagram_url = get_plantuml_url(plantuml_code, 'svg')
        except Exception as e:
            print(f"Error generating diagram: {e}")

    # Save to DB
    req = Requirement(
        raw_text=text,
        parsed_json=parsed,
        diagram_url=diagram_url,
        plantuml_code=plantuml_code,
    )
    db.session.add(req)
    db.session.commit()

    return jsonify({
        'id': req.id, 
        'parsed': parsed,
        'diagram_url': diagram_url,
        'plantuml_code': plantuml_code
    })
