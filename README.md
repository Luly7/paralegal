# Paralegal AI Agent

An AI-powered paralegal system that monitors Monday.com for case status changes
and automatically sends email updates to clients and case managers via Mailjun.

---

## Architecture

```
Monday.com status change
        │
        ▼
FastAPI Webhook Server  ←── Layer 2 (Monday.com + Mailjun tools)
        │
        ▼
LangGraph Paralegal Agent  ←── Layer 1 (AI paralegal brain)
        │
   ┌────┴────┐
   ▼         ▼
Client    Case Manager   ←── Layer 3 (output: emails)
Email       Email
```

---

## Mac Setup (Prototype)

### 1. Clone / create the project folder
```bash
cd ~/Desktop
# The folder is already created — just enter it
cd paralegal_agent
```

### 2. Create a virtual environment
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
```bash
cp .env.example .env
# Open .env in any text editor and fill in your API keys
```

Required values:
| Variable | Where to find it |
|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com |
| `MONDAY_API_KEY` | Monday.com → Profile → Admin → API |
| `MONDAY_BOARD_ID` | URL when viewing your board: monday.com/boards/**12345678** |
| `MAILJUN_API_KEY` | Mailjun dashboard → API Keys |
| `MAILJUN_FROM_EMAIL` | Your firm's sending email address |
| `WEBHOOK_SECRET` | Create any random string; paste same value in Monday.com webhook config |

### 5. Set up Monday.com board columns
Your Monday.com board items must have these columns (titles must match exactly):
- `Status` — the column whose changes trigger the agent
- `Client Name`
- `Client Email`
- `Case Manager`
- `Case Manager Email`

### 6. Start the server
```bash
cd server
python webhook_server.py
```
You should see: `Starting Paralegal Agent Webhook Server on port 8000`

### 7. Expose local server for testing (Mac prototype only)
Install ngrok: https://ngrok.com/download
```bash
ngrok http 8000
```
Copy the `https://xxxx.ngrok.io` URL — you'll paste this into Monday.com.

### 8. Register the webhook in Monday.com
1. Go to your board → Integrations → Webhooks
2. Add webhook URL: `https://xxxx.ngrok.io/webhook`
3. Select trigger: **When status changes**
4. Save — Monday.com will send a challenge, your server auto-responds

---

## Testing

Check the server is alive:
```bash
curl http://localhost:8000/health
```

Simulate a Monday.com event:
```bash
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "event": {
      "type": "update_column_value",
      "columnTitle": "Status",
      "pulseId": "YOUR_ITEM_ID",
      "value": {"label": {"text": "In Review"}}
    }
  }'
```

---

## Production (Windows / In-House Server)

1. Copy this entire folder to the Windows machine
2. Install Python 3.11+ from python.org
3. Repeat steps 2–6 above (use `venv\Scripts\activate` on Windows)
4. Replace ngrok with router port forwarding:
   - Forward external port 8000 → internal server IP port 8000
   - Update Monday.com webhook URL to: `http://YOUR_PUBLIC_IP:8000/webhook`

---

## File Structure

```
paralegal_agent/
├── .env.example          # API key template
├── requirements.txt
├── agent/
│   └── paralegal_agent.py   # LangGraph workflow (Layer 1)
├── tools/
│   ├── monday_tool.py       # Monday.com API (Layer 2)
│   └── mailjun_tool.py      # Mailjun email API (Layer 2)
└── server/
    └── webhook_server.py    # FastAPI trigger server
```
