import os
import glob

link_html = """      <a href="http://localhost:8501" target="_blank" style="color: #00C9A7;">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
        Executive Bot (Python)
      </a>
    </nav>"""

html_files = glob.glob('/home/abinav/Projects/Project Argus/*.html')

for filepath in html_files:
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if "Executive Bot" not in content:
        # replace </nav> with the new link + </nav>
        content = content.replace('    </nav>', link_html)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {os.path.basename(filepath)}")
