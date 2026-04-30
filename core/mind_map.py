"""
Mind Map Generator - Create beautiful hierarchical mind maps from documents.
"""
from typing import List, Dict, Any, Optional
from pathlib import Path
import json
import os

from groq import Groq

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from main import DATA_DIR

MINDMAP_DIR = DATA_DIR / "outputs" / "mindmaps"
MINDMAP_DIR.mkdir(parents=True, exist_ok=True)

# Groq for text generation
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.3-70b-versatile"


class MindMapGenerator:
    """Generate interactive mind maps from document content."""
    
    def __init__(self, rag_system):
        self.rag = rag_system
        self.groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None
    
    def _generate_text(self, prompt: str) -> str:
        """Generate text using Groq."""
        if self.groq_client:
            response = self.groq_client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=2048
            )
            return response.choices[0].message.content
        else:
            raise Exception("GROQ_API_KEY not set. Please add it to your .env file.")
    
    def generate_mind_map(
        self, 
        topic: Optional[str] = None,
        output_name: str = "mind_map"
    ) -> Dict[str, Any]:
        """Generate a mind map from documents."""
        
        # Get content from RAG system
        if topic:
            query_embedding = self.rag._embed(topic)
            results = self.rag.collection.query(
                query_embeddings=[query_embedding],
                n_results=10,
                include=["documents", "metadatas"]
            )
            content = "\n\n".join(results["documents"][0]) if results["documents"][0] else ""
        else:
            all_docs = self.rag.collection.get(include=["documents"])
            content = "\n\n".join(all_docs["documents"][:10]) if all_docs["documents"] else ""
        
        if not content:
            return {"error": "No content found to create mind map"}
        
        # Truncate content to avoid token limits
        content = content[:4000]
        
        # Extract structure using Groq
        structure = self._extract_structure(content, topic)
        
        # Create visualization
        output_path = self._create_visualization(structure, output_name)
        
        return {
            "output_path": output_path,
            "nodes": len(structure.get("branches", [])),
            "edges": 0,
            "topic": topic or "Document Overview"
        }
    
    def _extract_structure(self, content: str, topic: Optional[str] = None) -> Dict[str, Any]:
        """Extract hierarchical mind map structure using Groq."""
        
        topic_str = f'about "{topic}"' if topic else "from the documents"
        
        prompt = f"""Analyze this content and create a detailed hierarchical mind map structure {topic_str}.

Content:
{content}

Create a mind map with 4 levels:
- Level 0: 1 central topic (main subject)
- Level 1: 3-5 main branches (major categories)
- Level 2: 2-4 sub-topics per branch (specific areas)
- Level 3: 2-4 leaf details per sub-topic (key facts, bullet points, specifics)

IMPORTANT: Level 3 leaf nodes should contain specific details, facts, numbers, or key points from the content.

Return ONLY a valid JSON object in this exact format:
{{
    "central_topic": "Main Topic Title",
    "branches": [
        {{
            "id": "b1",
            "label": "Category Name",
            "children": [
                {{
                    "id": "b1c1", 
                    "label": "Sub-topic Name",
                    "children": [
                        {{"id": "b1c1d1", "label": "Specific detail or fact"}},
                        {{"id": "b1c1d2", "label": "Another key point"}},
                        {{"id": "b1c1d3", "label": "Important specification"}}
                    ]
                }},
                {{
                    "id": "b1c2",
                    "label": "Another Sub-topic",
                    "children": [
                        {{"id": "b1c2d1", "label": "Detail point 1"}},
                        {{"id": "b1c2d2", "label": "Detail point 2"}}
                    ]
                }}
            ]
        }},
        {{
            "id": "b2", 
            "label": "Another Category",
            "children": [
                {{
                    "id": "b2c1",
                    "label": "Sub-topic",
                    "children": [
                        {{"id": "b2c1d1", "label": "Specific detail"}}
                    ]
                }}
            ]
        }}
    ]
}}

Rules:
- Keep branch labels concise (2-4 words)
- Leaf node labels can be longer (up to 8 words) to capture specific details
- Extract actual facts, numbers, and specifics from the content for leaf nodes
- Return ONLY valid JSON, no explanation or markdown."""

        response_text = self._generate_text(prompt)
        
        # Parse JSON from response
        try:
            text = response_text
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            
            return json.loads(text.strip())
        except (json.JSONDecodeError, IndexError):
            return {
                "central_topic": topic or "Document Overview",
                "branches": [
                    {"id": "b1", "label": "Main Content", "children": []}
                ]
            }
    
    def _create_visualization(self, structure: Dict[str, Any], output_name: str) -> str:
        """Create a beautiful hierarchical mind map HTML visualization."""
        
        central_topic = structure.get("central_topic", "Mind Map")
        branches = structure.get("branches", [])
        
        # Generate the HTML with embedded CSS and JavaScript
        html_content = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{central_topic} - Mind Map</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            min-height: 100vh;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            overflow: auto;
            padding: 40px;
        }}
        
        .map-title {{
            position: fixed;
            top: 20px;
            left: 50%;
            transform: translateX(-50%);
            color: #e2e8f0;
            font-size: 14px;
            text-transform: uppercase;
            letter-spacing: 4px;
            opacity: 0.7;
            z-index: 100;
        }}
        
        .mind-map-container {{
            display: flex;
            align-items: center;
            min-width: max-content;
            padding: 60px 20px 20px 20px;
        }}
        
        /* Central Node */
        .central-node {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 24px 40px;
            border-radius: 12px;
            font-size: 18px;
            font-weight: 600;
            text-align: center;
            min-width: 180px;
            max-width: 280px;
            box-shadow: 0 10px 40px rgba(102, 126, 234, 0.5);
            position: relative;
            z-index: 10;
            flex-shrink: 0;
        }}
        
        /* Connector from central to branches */
        .central-connector {{
            width: 50px;
            height: 2px;
            background: linear-gradient(90deg, #667eea, #4a5568);
            flex-shrink: 0;
        }}
        
        /* Level 1: Branches container (vertical stack) */
        .branches-container {{
            display: flex;
            flex-direction: column;
            position: relative;
            padding-left: 2px;
        }}
        
        /* Vertical line connecting branches */
        .branches-container::before {{
            content: '';
            position: absolute;
            left: 0;
            top: 20px;
            bottom: 20px;
            width: 2px;
            background: linear-gradient(180deg, #4a5568, #667eea, #4a5568);
        }}
        
        /* Each branch row - horizontal flow */
        .branch-row {{
            display: flex;
            align-items: center;
            padding: 10px 0;
        }}
        
        /* Horizontal connector to branch */
        .branch-connector {{
            width: 30px;
            height: 2px;
            background: #4a5568;
            flex-shrink: 0;
        }}
        
        /* Level 1: Branch node */
        .branch-node {{
            background: linear-gradient(135deg, #2d3748 0%, #4a5568 100%);
            color: #e2e8f0;
            padding: 14px 28px;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 500;
            min-width: 160px;
            max-width: 220px;
            border-left: 4px solid #667eea;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
            cursor: pointer;
            transition: all 0.3s ease;
            position: relative;
            flex-shrink: 0;
        }}
        
        .branch-node:hover {{
            transform: translateX(5px);
            box-shadow: 0 6px 25px rgba(0, 0, 0, 0.4);
        }}
        
        .branch-node .expand-icon {{
            position: absolute;
            right: 12px;
            top: 50%;
            transform: translateY(-50%);
            color: #a78bfa;
            font-size: 14px;
            transition: transform 0.3s ease;
        }}
        
        .branch-node.collapsed .expand-icon {{
            transform: translateY(-50%) rotate(-90deg);
        }}
        
        /* Connector from branch to children */
        .branch-to-children {{
            width: 30px;
            height: 2px;
            background: #60a5fa;
            flex-shrink: 0;
        }}
        
        /* Level 2: Children container - vertical stack to the RIGHT of branch */
        .children-container {{
            display: flex;
            flex-direction: column;
            position: relative;
            padding-left: 2px;
        }}
        
        .children-container.hidden {{
            display: none;
        }}
        
        /* Vertical line for children */
        .children-container::before {{
            content: '';
            position: absolute;
            left: 0;
            top: 18px;
            bottom: 18px;
            width: 2px;
            background: linear-gradient(180deg, #60a5fa, #3b82f6, #60a5fa);
        }}
        
        /* Each child row - horizontal flow */
        .child-row {{
            display: flex;
            align-items: center;
            padding: 6px 0;
        }}
        
        /* Connector to child node */
        .child-connector {{
            width: 25px;
            height: 2px;
            background: #60a5fa;
            flex-shrink: 0;
        }}
        
        /* Level 2: Child node */
        .child-node {{
            background: linear-gradient(135deg, #1e3a5f 0%, #2d5a87 100%);
            color: #93c5fd;
            padding: 12px 22px;
            border-radius: 6px;
            font-size: 13px;
            font-weight: 500;
            min-width: 150px;
            max-width: 220px;
            border-left: 3px solid #60a5fa;
            box-shadow: 0 3px 15px rgba(0, 0, 0, 0.25);
            cursor: pointer;
            transition: all 0.3s ease;
            position: relative;
            flex-shrink: 0;
        }}
        
        .child-node:hover {{
            transform: translateX(3px);
            background: linear-gradient(135deg, #2d5a87 0%, #3b82f6 100%);
        }}
        
        .child-node .expand-icon {{
            position: absolute;
            right: 10px;
            top: 50%;
            transform: translateY(-50%);
            color: #93c5fd;
            font-size: 12px;
            transition: transform 0.3s ease;
        }}
        
        .child-node.collapsed .expand-icon {{
            transform: translateY(-50%) rotate(-90deg);
        }}
        
        /* Connector from child to grandchildren */
        .child-to-grandchildren {{
            width: 25px;
            height: 2px;
            background: #2dd4bf;
            flex-shrink: 0;
        }}
        
        /* Level 3: Grandchildren container - vertical stack to the RIGHT of child */
        .grandchildren-container {{
            display: flex;
            flex-direction: column;
            position: relative;
            padding-left: 2px;
        }}
        
        .grandchildren-container.hidden {{
            display: none;
        }}
        
        /* Vertical line for grandchildren */
        .grandchildren-container::before {{
            content: '';
            position: absolute;
            left: 0;
            top: 14px;
            bottom: 14px;
            width: 2px;
            background: linear-gradient(180deg, #2dd4bf, #14b8a6, #2dd4bf);
        }}
        
        /* Each grandchild row */
        .grandchild-row {{
            display: flex;
            align-items: center;
            padding: 4px 0;
        }}
        
        /* Connector to grandchild node */
        .grandchild-connector {{
            width: 20px;
            height: 2px;
            background: #2dd4bf;
            flex-shrink: 0;
        }}
        
        /* Level 3: Grandchild (leaf) node */
        .grandchild-node {{
            background: linear-gradient(135deg, #134e4a 0%, #0f766e 100%);
            color: #5eead4;
            padding: 10px 18px;
            border-radius: 5px;
            font-size: 12px;
            min-width: 180px;
            max-width: 300px;
            border-left: 3px solid #2dd4bf;
            box-shadow: 0 2px 12px rgba(0, 0, 0, 0.2);
            transition: all 0.3s ease;
            flex-shrink: 0;
        }}
        
        .grandchild-node:hover {{
            transform: translateX(3px);
            background: linear-gradient(135deg, #0f766e 0%, #14b8a6 100%);
        }}
        
        /* Controls */
        .controls {{
            position: fixed;
            bottom: 20px;
            right: 20px;
            display: flex;
            gap: 10px;
            z-index: 100;
        }}
        
        .control-btn {{
            background: rgba(102, 126, 234, 0.3);
            border: 1px solid rgba(102, 126, 234, 0.5);
            color: #e2e8f0;
            padding: 10px 20px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 13px;
            transition: all 0.3s ease;
            backdrop-filter: blur(10px);
        }}
        
        .control-btn:hover {{
            background: rgba(102, 126, 234, 0.5);
            transform: translateY(-2px);
        }}
    </style>
</head>
<body>
    <div class="map-title">Mind Map</div>
    
    <div class="mind-map-container">
        <div class="central-node">{central_topic}</div>
        <div class="central-connector"></div>
        
        <div class="branches-container">
            {self._generate_branches_html(branches)}
        </div>
    </div>
    
    <div class="controls">
        <button class="control-btn" onclick="expandAll()">Expand All</button>
        <button class="control-btn" onclick="collapseAll()">Collapse All</button>
    </div>
    
    <script>
        // Toggle children visibility for branch nodes
        document.querySelectorAll('.branch-node').forEach(node => {{
            node.addEventListener('click', function(e) {{
                e.stopPropagation();
                const row = this.closest('.branch-row');
                const children = row.querySelector('.children-container');
                if (children) {{
                    children.classList.toggle('hidden');
                    this.classList.toggle('collapsed');
                }}
            }});
        }});
        
        // Toggle grandchildren visibility for child nodes
        document.querySelectorAll('.child-node').forEach(node => {{
            node.addEventListener('click', function(e) {{
                e.stopPropagation();
                const row = this.closest('.child-row');
                const grandchildren = row.querySelector('.grandchildren-container');
                if (grandchildren) {{
                    grandchildren.classList.toggle('hidden');
                    this.classList.toggle('collapsed');
                }}
            }});
        }});
        
        function expandAll() {{
            document.querySelectorAll('.children-container, .grandchildren-container').forEach(el => {{
                el.classList.remove('hidden');
            }});
            document.querySelectorAll('.branch-node, .child-node').forEach(el => {{
                el.classList.remove('collapsed');
            }});
        }}
        
        function collapseAll() {{
            document.querySelectorAll('.children-container, .grandchildren-container').forEach(el => {{
                el.classList.add('hidden');
            }});
            document.querySelectorAll('.branch-node, .child-node').forEach(el => {{
                el.classList.add('collapsed');
            }});
        }}
    </script>
</body>
</html>'''
        
        output_path = MINDMAP_DIR / f"{output_name}.html"
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return str(output_path)
    
    def _generate_branches_html(self, branches: List[Dict]) -> str:
        """Generate HTML for branches - all levels flow horizontally to the right."""
        html = ""
        for branch in branches:
            has_children = branch.get("children") and len(branch.get("children", [])) > 0
            expand_icon = '<span class="expand-icon">›</span>' if has_children else ''
            
            children_html = ""
            if has_children:
                children_html = '<div class="branch-to-children"></div><div class="children-container">'
                for child in branch.get("children", []):
                    has_grandchildren = child.get("children") and len(child.get("children", [])) > 0
                    child_expand_icon = '<span class="expand-icon">›</span>' if has_grandchildren else ''
                    
                    grandchildren_html = ""
                    if has_grandchildren:
                        grandchildren_html = '<div class="child-to-grandchildren"></div><div class="grandchildren-container">'
                        for grandchild in child.get("children", []):
                            grandchildren_html += f'''
                                <div class="grandchild-row">
                                    <div class="grandchild-connector"></div>
                                    <div class="grandchild-node">{grandchild.get("label", "")}</div>
                                </div>'''
                        grandchildren_html += '</div>'
                    
                    children_html += f'''
                        <div class="child-row">
                            <div class="child-connector"></div>
                            <div class="child-node">{child.get("label", "")}{child_expand_icon}</div>
                            {grandchildren_html}
                        </div>'''
                children_html += '</div>'
            
            html += f'''
                <div class="branch-row">
                    <div class="branch-connector"></div>
                    <div class="branch-node">{branch.get("label", "")}{expand_icon}</div>
                    {children_html}
                </div>'''
        
        return html
