"""
Test script to verify Google Gemini API key is working.
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from google import genai

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

if not GOOGLE_API_KEY:
    print("❌ GOOGLE_API_KEY not found in .env file!")
    exit(1)

print(f"🔑 API Key found: {GOOGLE_API_KEY[:10]}...{GOOGLE_API_KEY[-4:]}")

try:
    # Initialize client
    client = genai.Client(api_key=GOOGLE_API_KEY)
    
    # Test 1: Text generation
    print("\n📝 Testing text generation...")
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents="Say 'Hello, the API is working!' in one sentence."
    )
    print(f"✅ Response: {response.text}")
    
    # Test 2: Embeddings
    print("\n🔢 Testing embeddings...")
    embedding_result = client.models.embed_content(
        model="gemini-embedding-001",  # Changed from text-embedding-004
        contents="Test embedding"
    )
    print(f"✅ Embedding generated: {len(embedding_result.embeddings[0].values)} dimensions")
    
    print("\n🎉 All tests passed! Your API key is working correctly.")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    print("\nPlease check:")
    print("1. Your API key is valid")
    print("2. You have enabled the Gemini API")
    print("3. Get a new key at: https://makersuite.google.com/app/apikey")
