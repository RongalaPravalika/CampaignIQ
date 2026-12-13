import os
from dotenv import load_dotenv
from google import genai

load_dotenv(".env", override=True)

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

response = client.models.generate_content(
    model="gemini-3.1-flash-lite",
    contents="Reply with exactly: AI AGENT CONNECTED SUCCESSFULLY"
)

print(response.text)