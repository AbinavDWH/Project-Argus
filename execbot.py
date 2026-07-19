import sys
import json
import urllib.request
import re
import traceback
import io
import contextlib
import base64

def run_bot(prompt):
    ollama_url = "http://localhost:11434/api/generate"
    system_prompt = (
        "You are an AI data assistant for a high-ranking official. "
        "If the user asks for data analysis, math, or a graph, YOU MUST write Python code. "
        "Wrap your code in exactly this format:\n```python\n# your code\n```\n"
        "To generate a graph, use matplotlib. DO NOT call plt.show() and DO NOT save files to disk (e.g. no plt.savefig). The system will automatically "
        "extract the active matplotlib figure and send it to the official. "
        "You have pandas as pd, numpy as np, and matplotlib.pyplot as plt available."
    )
    
    payload = {
        "model": "qwen3.5:9b",
        "prompt": prompt,
        "system": system_prompt,
        "stream": False
    }
    
    try:
        req = urllib.request.Request(ollama_url, data=json.dumps(payload).encode('utf-8'),
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode())
            response_text = result.get('response', '')
    except Exception as e:
        print(json.dumps({"error": f"Ollama error: {str(e)}"}))
        return

    output_data = {
        "text": response_text,
        "code_output": "",
        "image_base64": None
    }
    
    code_match = re.search(r"```python\n(.*?)\n```", response_text, re.DOTALL)
    
    if code_match:
        code = code_match.group(1)
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            try:
                import matplotlib.pyplot as plt
                import pandas as pd
                import numpy as np
                plt.close('all')
                exec_globals = {"plt": plt, "pd": pd, "np": np}
                exec(code, exec_globals)
                
                if plt.get_fignums():
                    fig = plt.gcf()
                    buf = io.BytesIO()
                    fig.savefig(buf, format='png')
                    buf.seek(0)
                    img_b64 = base64.b64encode(buf.read()).decode('utf-8')
                    output_data["image_base64"] = img_b64
                    
            except Exception:
                output_data["code_output"] = traceback.format_exc()
                
        stdout_val = f.getvalue()
        if stdout_val:
            output_data["code_output"] = stdout_val + "\n" + output_data["code_output"]
            
    print(json.dumps(output_data))

if __name__ == "__main__":
    if len(sys.argv) > 1:
        run_bot(sys.argv[1])
    else:
        print(json.dumps({"error": "No prompt provided"}))
