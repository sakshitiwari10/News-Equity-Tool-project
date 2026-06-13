from flask import Flask, request, jsonify, render_template
import os
import ssl
import urllib.request
from dotenv import load_dotenv
from newspaper import Article
from google import genai

app = Flask(__name__)

# Load API key
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("API key not found. Check your .env file.")

# Initialize Gemini client
client = genai.Client(api_key=api_key)

def scrape_url(url):
    """Scrape article text using newspaper3k with SSL/DNS fallback"""
    try:
        # Create unverified SSL context
        gcontext = ssl.create_default_context()
        gcontext.check_hostname = False
        gcontext.verify_mode = ssl.CERT_NONE
        
        # Set opener with SSL context
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=gcontext))
        urllib.request.install_opener(opener)
        
        article = Article(url)
        article.download()
        article.parse()
        return article.text
    except Exception as e:
        print(f"Error scraping {url}: {e}")
        return None

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/process", methods=["POST"])
def process():
    data = request.json
    urls = data.get("urls", [])
    question = data.get("question", "")
    manual_text = data.get("manualText", "")
    model_choice = data.get("model", "gemini-1.5-flash-latest")
    language = data.get("language", "en")

    scraped_text = ""
    for url in urls:
        scraped = scrape_url(url)
        if scraped:
            scraped_text += scraped + "\n\n"

    # Use manual text if scraping fails
    if not scraped_text.strip() and manual_text.strip():
        scraped_text = manual_text

    if not scraped_text.strip():
        return jsonify({"status": "error", "message": "No valid text found from URLs or manual input."})

    # Language toggle logic (English/Hindi)
    if language == "hi":
        system_prompt = f"""
        आप एक इक्विटी रिसर्च विश्लेषक हैं। निम्नलिखित रिपोर्ट्स के आधार पर:
        {scraped_text}
        प्रश्न का उत्तर हिंदी में दीजिए: {question}
        """
    else:
        system_prompt = f"""
        You are an equity research analyst. Based on the following reports:
        {scraped_text}
        Answer the question in English: {question}
        """

    response = client.models.generate_content(
        model=model_choice,
        contents=system_prompt
    )

    return jsonify({"status": "success", "answer": response.text})

if __name__ == "__main__":
    app.run(debug=True)