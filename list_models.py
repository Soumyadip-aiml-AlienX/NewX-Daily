import requests
import json

url = "https://generativelanguage.googleapis.com/v1beta/models?key=AIzaSyDI02mIUUVEnySSWTErwuToLGAJ6Rx6Qfs"
r = requests.get(url)
models = r.json().get("models", [])
print("Available Gemini models for text generation:")
for m in models:
    if "gemini" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", []):
        print(f" - {m['name'].replace('models/', '')}")
