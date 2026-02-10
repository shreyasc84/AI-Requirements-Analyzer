import os
import json
import urllib.request
import urllib.error
import time

def _get_api_key() -> str:
    return os.environ.get('GEMINI_API_KEY', '')

PROMPT_TEMPLATE = '''
You are a requirements analyst. Extract the following from the given requirements text and return ONLY a valid JSON object with no additional text or markdown formatting.

Requirements text:
{text}

Return exactly this JSON structure:
{{
  "functional_requirements": [{{"id": "FR-1", "text": "description of functional requirement"}}],
  "non_functional_requirements": [{{"id": "NFR-1", "text": "description of non-functional requirement"}}],
  "actors": ["actor name"],
  "assumptions": ["assumption text"],
  "clarifying_questions": ["question text"]
}}

IMPORTANT: Return ONLY the JSON object, no markdown formatting, no code blocks, no additional text.
'''

PLANTUML_PROMPT = '''
Generate a PlantUML use case diagram using ONLY the actors and functional requirements provided.

Rules:
1. Use all actors exactly as listed.
2. Create one use case for each functional requirement.
3. Connect actors to use cases only when the actor is explicitly mentioned in the requirement text.
4. Do not invent new actors or use cases.
5. Output must start with @startuml and end with @enduml.

Actors:
{actors}

Functional Requirements:
{functional_requirements}

Return ONLY the PlantUML code. No explanations, no markdown formatting.
'''

def _call_gemini(prompt: str) -> dict:
    # Use gemini-2.5-flash which is available in free tier with better quota
    api_key = _get_api_key()
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/gemini-2.5-flash:generateContent"
        f"?key={api_key}"
    )
    payload = {
        "contents": [
            {"parts": [{"text": prompt}]}
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 8192,
            "topP": 0.95,
            "topK": 40
        }
    }
    data = json.dumps(payload).encode("utf-8")
    
    max_retries = 3
    retry_delay = 2  # Start with 2 seconds for free tier
    
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(
                endpoint,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                resp_data = resp.read().decode("utf-8")
                return json.loads(resp_data)
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8')
            if e.code == 429 and attempt < max_retries - 1:
                # Rate limited - wait longer for free tier
                print(f"Rate limited, retrying in {retry_delay}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay *= 2
                continue
            elif e.code == 400:
                return {"error": f"Bad Request: {error_body}"}
            else:
                return {"error": f"HTTPError {e.code}: {error_body}"}
        except urllib.error.URLError as e:
            return {"error": f"Network error: {str(e)}"}
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}"}

def _extract_text(response: dict) -> str:
    """Extract text from Gemini API response with robust error handling."""
    try:
        if "candidates" not in response:
            return ""
        
        candidates = response["candidates"]
        if not candidates or len(candidates) == 0:
            return ""
        
        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        
        if not parts or len(parts) == 0:
            return ""
        
        return parts[0].get("text", "")
    except (KeyError, IndexError, TypeError):
        return ""

def _clean_json_text(text: str) -> str:
    """Remove markdown code blocks and clean JSON text."""
    text = text.strip()
    
    # Remove markdown code blocks
    if text.startswith("```json"):
        text = text[7:]  # Remove ```json
    elif text.startswith("```"):
        text = text[3:]  # Remove ```
    
    if text.endswith("```"):
        text = text[:-3]  # Remove trailing ```
    
    return text.strip()

def _normalize_actor_name(name: str) -> str:
    return " ".join(name.replace("\"", "").split()).strip()

def _format_use_case(req: dict) -> str:
    req_id = str(req.get('id', '')).strip()
    text = str(req.get('text', '')).strip()
    if req_id and text:
        return f"{req_id} {text}"
    return text or req_id or "System Function"

def _find_related_actors(requirement_text: str, actors: list) -> list:
    text_lower = requirement_text.lower()
    related = []
    for actor in actors:
        if actor.lower() in text_lower:
            related.append(actor)
    if related:
        return related
    # Heuristic fallbacks
    for actor in actors:
        if "admin" in actor.lower() and "admin" in text_lower:
            return [actor]
        if "staff" in actor.lower() and "staff" in text_lower:
            return [actor]
    return [actors[0]] if actors else []

def build_plantuml_from_json(parsed_data: dict) -> str:
    """Deterministically build a PlantUML use case diagram from parsed JSON."""
    actors = [_normalize_actor_name(a) for a in parsed_data.get('actors', []) if a]
    requirements = parsed_data.get('functional_requirements', []) or []

    if not actors:
        actors = ["User"]

    lines = ["@startuml", "left to right direction"]

    # Actors
    for actor in actors:
        safe_actor = actor.replace('"', "")
        lines.append(f"actor \"{safe_actor}\"")

    lines.append("")
    lines.append("rectangle \"System\" {")

    # Use cases and links
    for req in requirements:
        use_case = _format_use_case(req).replace('"', "'")
        lines.append(f"  (\"{use_case}\")")
        related_actors = _find_related_actors(use_case, actors)
        for actor in related_actors:
            safe_actor = actor.replace('"', "")
            lines.append(f"  \"{safe_actor}\" --> (\"{use_case}\")")

    lines.append("}")
    lines.append("@enduml")

    return "\n".join(lines)

def generate_plantuml(parsed_data: dict) -> str:
    """Generate PlantUML diagram syntax from parsed requirements with fallback."""
    # Deterministic first pass
    deterministic = build_plantuml_from_json(parsed_data)

    # Use Gemini for refinement when available
    if not _get_api_key():
        return deterministic

    fr_text = "\n".join([f"- {req.get('id', '')}: {req.get('text', '')}" for req in parsed_data.get('functional_requirements', [])])
    actors_text = ", ".join(parsed_data.get('actors', []))

    if not fr_text or not actors_text:
        return deterministic

    prompt = PLANTUML_PROMPT.format(
        functional_requirements=fr_text,
        actors=actors_text
    )

    response = _call_gemini(prompt)
    if "error" in response:
        print(f"PlantUML generation error: {response['error']}")
        return deterministic

    plantuml_text = _clean_json_text(_extract_text(response))
    if not plantuml_text:
        return deterministic

    if '@startuml' not in plantuml_text:
        plantuml_text = '@startuml\n' + plantuml_text
    if '@enduml' not in plantuml_text:
        plantuml_text = plantuml_text + '\n@enduml'

    return plantuml_text

def process_requirements(text: str) -> str:
    """Process requirements text using Gemini API and return structured JSON."""
    if not _get_api_key():
        sample = {
            'functional_requirements': [
                {'id': 'FR-1', 'text': 'User can log in using email and password.'}
            ],
            'non_functional_requirements': [
                {'id': 'NFR-1', 'text': 'System must respond within 2 seconds.'}
            ],
            'actors': ['User', 'Admin'],
            'assumptions': ['Email verification will be available later'],
            'clarifying_questions': ['Should password reset use email or SMS?']
        }
        return json.dumps(sample)

    prompt = PROMPT_TEMPLATE.format(text=text)
    response = _call_gemini(prompt)

    # Check for API errors
    if "error" in response:
        print(f"Gemini API error: {response['error']}")
        return json.dumps(response)

    # Extract text from response
    text_out = _extract_text(response)
    if not text_out:
        return json.dumps({"error": "Empty response from model", "response": response})

    # Clean markdown formatting
    text_out = _clean_json_text(text_out)
    
    # Parse JSON
    try:
        # Try to parse the JSON
        parsed = json.loads(text_out)
        
        # Validate required fields
        required_fields = ['functional_requirements', 'non_functional_requirements', 
                          'actors', 'assumptions', 'clarifying_questions']
        for field in required_fields:
            if field not in parsed:
                parsed[field] = []
        
        return json.dumps(parsed)
    except json.JSONDecodeError as e:
        print(f"JSON parsing error: {e}")
        print(f"Raw response length: {len(text_out)}")
        
        # Try to fix incomplete JSON by adding closing braces
        try:
            # Attempt to fix incomplete JSON
            fixed_text = text_out.strip()
            
            # Count braces to see what's missing
            open_braces = fixed_text.count('{')
            close_braces = fixed_text.count('}')
            open_brackets = fixed_text.count('[')
            close_brackets = fixed_text.count(']')
            
            # Add missing closing characters
            if open_brackets > close_brackets:
                fixed_text += ']' * (open_brackets - close_brackets)
            if open_braces > close_braces:
                fixed_text += '}' * (open_braces - close_braces)
            
            # Try parsing the fixed version
            parsed = json.loads(fixed_text)
            print("Successfully recovered from incomplete JSON")
            
            # Validate and fill missing fields
            required_fields = ['functional_requirements', 'non_functional_requirements', 
                              'actors', 'assumptions', 'clarifying_questions']
            for field in required_fields:
                if field not in parsed:
                    parsed[field] = []
            
            return json.dumps(parsed)
        except:
            # If fixing doesn't work, return error
            return json.dumps({
                "error": f"Model did not return valid JSON: {str(e)}", 
                "raw": text_out[:500]  # Limit raw output to avoid overwhelming response
            })
