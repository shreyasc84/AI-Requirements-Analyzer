import os
import base64
import zlib

UML_DIR = os.path.join(os.path.dirname(__file__), '..', 'uml_diagrams')

def get_plantuml_url(plantuml_text: str, format: str = 'svg') -> str:
    """Generate PlantUML server URL for rendering diagram using base64 encoding.
    
    Args:
        plantuml_text: PlantUML diagram text
        format: Output format ('svg', 'png', 'txt')
    
    Returns:
        URL to render the diagram
    """
    try:
        # Kroki.io expects base64-encoded (optionally compressed) content
        # Compress with zlib for smaller URLs
        compressed = zlib.compress(plantuml_text.encode('utf-8'))
        # Encode to base64
        encoded = base64.urlsafe_b64encode(compressed).decode('utf-8')
        
        # Use kroki.io which is reliable and supports base64
        return f"https://kroki.io/plantuml/{format}/{encoded}"
    except Exception as e:
        print(f"Error encoding PlantUML: {e}")
        return None

def save_plantuml(text: str, name: str = 'diagram') -> str:
    """Save PlantUML text to file."""
    os.makedirs(UML_DIR, exist_ok=True)
    path = os.path.join(UML_DIR, f"{name}.puml")
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return path
