import streamlit as st
import google.generativeai as genai
import re
import matplotlib.pyplot as plt
import io
import contextlib
import traceback
import pandas as pd
import numpy as np

# --- 1. Authentication ---
# Ensures the app is "only for higher official"
def check_password():
    def password_entered():
        if st.session_state["password"] == "admin123": # Hardcoded password for demo
            st.session_state["password_correct"] = True
            del st.session_state["password"]
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        st.text_input("Enter Admin Password (admin123)", type="password", on_change=password_entered, key="password")
        return False
    elif not st.session_state["password_correct"]:
        st.text_input("Enter Admin Password (admin123)", type="password", on_change=password_entered, key="password")
        st.error("Incorrect password.")
        return False
    return True

if not check_password():
    st.stop()

# --- 2. App UI ---
st.title("Executive AI Chat & Data Analyst")
st.markdown("Welcome. I am your secure AI assistant capable of running data analyses and plotting data directly on this machine.")

api_key = st.sidebar.text_input("Gemini API Key", type="password")
if not api_key:
    st.sidebar.warning("Please enter your Gemini API Key to continue.")
    st.stop()

genai.configure(api_key=api_key)
# Using gemini-1.5-pro model for complex code reasoning
model = genai.GenerativeModel('gemini-1.5-pro')

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if "plot" in message and message["plot"] is not None:
            st.pyplot(message["plot"])
        if "code_output" in message and message["code_output"]:
            st.code(message["code_output"], language="text")

# --- 3. Chat and Execution Logic ---
SYSTEM_PROMPT = """
You are an AI assistant for a high-ranking official. 
Your goal is to provide data analysis, answer questions, and generate visualizations.
If the user asks for a graph or data processing, you MUST write Python code to do so.
Always enclose your Python code in a block like this:
```python
# your code here
```
To generate a graph, use `matplotlib.pyplot`. Do NOT call `plt.show()`, just create the plot using `fig, ax = plt.subplots()` or similar, and the system will automatically extract and display the active matplotlib figure.
You have access to `pandas` as `pd`, `numpy` as `np`, and `matplotlib.pyplot` as `plt`.
Make sure your plots look professional.
"""

prompt = st.chat_input("Ask for a data analysis or graph (e.g. 'Plot a bar chart of 5 random numbers')...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        
        # Build history for model
        contents = [{"role": "user", "parts": [SYSTEM_PROMPT]}]
        for msg in st.session_state.messages:
            role = "user" if msg["role"] == "user" else "model"
            # Strip out internal state from content we send to the LLM to save tokens
            contents.append({"role": role, "parts": [msg["content"]]})
        
        try:
            with st.spinner("Analyzing and thinking..."):
                response = model.generate_content(contents)
            response_text = response.text
            message_placeholder.markdown(response_text)
            
            # Check for python code
            code_match = re.search(r"```python\n(.*?)\n```", response_text, re.DOTALL)
            
            plot_fig = None
            code_output = ""
            
            if code_match:
                code = code_match.group(1)
                st.write("*(Executing Python script...)*")
                
                # Execute code and capture output/plot
                f = io.StringIO()
                with contextlib.redirect_stdout(f):
                    try:
                        # Clear any existing plots to prevent overlap
                        plt.close('all')
                        
                        # Provide a global environment with common libs
                        exec_globals = {
                            "plt": plt,
                            "pd": pd,
                            "np": np
                        }
                        
                        exec(code, exec_globals)
                        
                        # Check if a figure was created
                        if plt.get_fignums():
                            plot_fig = plt.gcf()
                            st.pyplot(plot_fig)
                            
                        code_output = f.getvalue()
                        if code_output:
                            st.code(code_output, language="text")
                            
                    except Exception as e:
                        error_msg = traceback.format_exc()
                        st.error(f"Error executing code:\n{error_msg}")
                        code_output = error_msg
            
            # Save to history
            st.session_state.messages.append({
                "role": "assistant", 
                "content": response_text,
                "plot": plot_fig,
                "code_output": code_output
            })
            
        except Exception as e:
            st.error(f"API Error: {e}")
