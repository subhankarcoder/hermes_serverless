from html import escape
from typing import Union, List, Dict, Any
import re


TAG_ABBR = {
    'd': 'div', 'p': 'p', 's': 'span', 'a': 'a', 'h1': 'h1', 'h2': 'h2', 
    'h3': 'h3', 'h4': 'h4', 'h5': 'h5', 'h6': 'h6', 'ul': 'ul', 'ol': 'ol', 
    'li': 'li', 'img': 'img', 'br': 'br', 'hr': 'hr', 'table': 'table', 
    'tr': 'tr', 'td': 'td', 'th': 'th', 'thead': 'thead', 'tbody': 'tbody', 
    'btn': 'button', 'inp': 'input', 'strong': 'strong', 'em': 'em'
}

ATTR_ABBR = {
    'c': 'class', 'i': 'id', 'h': 'href', 't': 'type', 'src': 'src', 
    'alt': 'alt', 'style': 'style', 'placeholder': 'placeholder'
}

SELF_CLOSING_TAGS = {'img', 'br', 'hr', 'input'}


def escape_preserve_template_vars(text: str) -> str:
    """Escape HTML but preserve {{variable}} placeholders."""
    template_vars = re.findall(r'\{\{[^}]+\}\}', text)
    temp_text = text
    placeholders = {}
    
    for idx, var in enumerate(template_vars):
        placeholder = f"___TEMP_{idx}___"
        placeholders[placeholder] = var
        temp_text = temp_text.replace(var, placeholder, 1)
    
    escaped_text = escape(temp_text)
    
    for placeholder, original in placeholders.items():
        escaped_text = escaped_text.replace(placeholder, original)
    
    return escaped_text


def render_attributes(attrs: Dict[str, Any]) -> str:
    """Convert attribute dictionary to HTML attribute string."""
    if not attrs:
        return ''
    
    attr_parts = []
    for key, value in attrs.items():
        full_key = ATTR_ABBR.get(key, key)
        escaped_value = escape_preserve_template_vars(str(value))
        attr_parts.append(f'{full_key}="{escaped_value}"')
    
    return ' ' + ' '.join(attr_parts) if attr_parts else ''


def element_to_html(element: Union[List, str]) -> str:
    """Convert element structure to HTML."""
    if isinstance(element, str):
        return escape_preserve_template_vars(element)
    
    if not isinstance(element, list) or len(element) == 0:
        return ''
    
    tag = TAG_ABBR.get(element[0], element[0])
    attrs = {}
    children_start_idx = 1
    
    if len(element) > 1 and isinstance(element[1], dict):
        attrs = element[1]
        children_start_idx = 2
    
    attr_str = render_attributes(attrs)
    
    if tag in SELF_CLOSING_TAGS:
        return f'<{tag}{attr_str} />'
    
    html = f'<{tag}{attr_str}>'
    
    for i in range(children_start_idx, len(element)):
        html += element_to_html(element[i])
    
    html += f'</{tag}>'
    return html


def json_to_html(structure: Union[List, Dict]) -> str:
    """Convert JSON structure to HTML."""
    body_html = element_to_html(structure)
    
    return f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>
<body>
    {body_html}
</body>
</html>'''
