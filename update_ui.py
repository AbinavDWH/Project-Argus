import os
import glob
import re

old_link = """      <a href="http://localhost:8501" target="_blank" style="color: #00C9A7;">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
        Executive Bot (Python)
      </a>
    </nav>"""

html_files = glob.glob('/home/abinav/Projects/Project Argus/*.html')

for filepath in html_files:
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if old_link in content:
        content = content.replace(old_link, "    </nav>")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

# Now modify console.html
console_path = '/home/abinav/Projects/Project Argus/console.html'
with open(console_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add nav link
nav_link = """<a href="#" data-nav="execbot" data-roles="director" class="role-hidden" onclick="showView('execbot')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>Executive Bot</a>"""
aichat_link_pattern = r'(<a href="#" data-nav="aichat".*?</a>)'
content = re.sub(aichat_link_pattern, r'\1\n        ' + nav_link, content)

# 2. Add view HTML
execbot_view = """
        <!-- ═══ EXECUTIVE BOT ═══ -->
        <div class="section-view" id="view-execbot" style="display:none;">
          <div class="section-header">Executive Bot (Python Data Analyst)</div>
          <div class="chat-container" id="execChatContainer">
            <div class="chat-messages" id="execChatMessages">
              <div class="chat-welcome">
                <div class="chat-welcome-icon">📈</div>
                <h3>Executive Data Analysis</h3>
                <p>I can execute Python code to generate graphs and analyze data. What would you like to analyze today?</p>
              </div>
            </div>
            <div class="chat-input-area">
              <div class="chat-input-row">
                <textarea class="chat-input" id="execChatInput" placeholder="Message Executive Bot..." rows="1" onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();sendExecChat()}"></textarea>
                <button class="chat-send-btn" onclick="sendExecChat()">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
                </button>
              </div>
            </div>
          </div>
        </div>
"""
aichat_view_end_pattern = r'(<!-- ═══ AI ASSISTANT ═══ -->.*?</div>\s*</div>\s*</div>)'
# Actually aichat view ends just before "</div>\n    </main>"
content = content.replace('      </div>\n    </main>', execbot_view + '\n      </div>\n    </main>')

# 3. Add JS function
execbot_js = """
    async function sendExecChat() {
      const input = document.getElementById('execChatInput');
      const text = input.value.trim();
      if (!text) return;
      input.value = '';
      
      const msgList = document.getElementById('execChatMessages');
      
      const userEl = document.createElement('div');
      userEl.className = 'chat-message user';
      userEl.innerHTML = `<div class="chat-bubble user">${text.replace(/</g, "&lt;")}</div>`;
      msgList.appendChild(userEl);
      
      const botEl = document.createElement('div');
      botEl.className = 'chat-message ai';
      botEl.innerHTML = `<div class="chat-bubble ai">Running python analysis...</div>`;
      msgList.appendChild(botEl);
      msgList.scrollTop = msgList.scrollHeight;
      
      try {
        const res = await fetch('/api/executive-chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt: text })
        });
        const data = await res.json();
        
        let html = data.text ? data.text.replace(/\\n/g, '<br>') : '';
        if (data.code_output) {
          html += `<pre style="background:var(--sidebar);color:#fff;padding:10px;border-radius:4px;margin-top:10px;font-size:0.8em;overflow-x:auto;"><code>${data.code_output.replace(/</g, "&lt;")}</code></pre>`;
        }
        if (data.image_base64) {
          html += `<div style="margin-top:10px;"><img src="data:image/png;base64,${data.image_base64}" style="max-width:100%; border-radius:4px;"/></div>`;
        }
        
        botEl.innerHTML = `<div class="chat-bubble ai">${html}</div>`;
      } catch (e) {
        botEl.innerHTML = `<div class="chat-bubble ai error">Error: ${e.message}</div>`;
      }
      msgList.scrollTop = msgList.scrollHeight;
    }
"""
content = content.replace('  </script>\n</body>', execbot_js + '\n  </script>\n</body>')

with open(console_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated console.html successfully")
