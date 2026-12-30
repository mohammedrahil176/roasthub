# RoastHub — AI GitHub Profile Roaster

**RoastHub** is a full-stack AI web application that fetches any public GitHub profile and its latest repositories, generates a razor-sharp developer roast powered by **Google Gemini (`gemini-2.5-flash`)**, calculates a **Developer Aura Score**, and exports a sleek neon share card as a downloadable PNG.

## Preview

<!-- Replace this placeholder with a screenshot or GIF of your RoastHub roast card -->
![RoastHub Roast Card Preview](preview.gif)
*(Placeholder: Add `preview.gif` or `screenshot.png` to the repository root to showcase RoastHub in action.)*

## Features

- **Real-Time GitHub Profile Analysis:** Fetches public profile metrics, bio, follower/following counts, top programming languages, total stars, and the 10 most recently updated public repositories via the GitHub Public REST API.
- **3 Roast Intensity Modes:** Choose between **Mild** (friendly banter), **Spicy** (sharp tech-Twitter sarcasm), and **Brutal** (full comedy roast).
- **Structured AI Roasts with Gemini 2.5 Flash:** Uses the official `google-genai` SDK with structured JSON schema enforcement for reliable `headline`, `roast`, `archetype`, and `aura_score` responses.
- **Animated Developer Aura Score:** Dynamic `1–100` progress bar with animated score counting and tier badge.
- **Downloadable Share Cards (`PNG`):** Exports the dark glassmorphic Roast Card cleanly as `<username>-roast.png` using `html2canvas` with CORS-safe avatar rendering.
- **1-Click Copy & Share:** Copies the roast headline, archetype, and text to your clipboard with instant toast feedback.
- **Dark Futuristic Neon UI:** `#0C0C0C` canvas, `Kanit` typography, glassmorphism surfaces, and `#00D2FF` / `#9D4EDD` neon accents, responsive across desktop and mobile.

## Project Structure

```text
.
├── app.py              # Flask backend, GitHub API client & Gemini 2.5 Flash integration
├── requirements.txt    # Python dependencies (flask, requests, google-genai, python-dotenv)
├── .env.example        # Environment variable template for GEMINI_API_KEY
├── .gitignore          # Ignores .env, venv/, __pycache__/, and *.pyc
├── README.md           # Project documentation & setup guide
├── static/
│   ├── style.css       # Dark neon theme, glassmorphism cards & responsive layout
│   └── script.js       # Fetch client, intensity controls, aura animation & PNG export
└── templates/
    └── index.html      # Main RoastHub UI & shareable roast card markup
```

## Setup & Installation

1. **Clone or open the project directory:**
   ```bash
   cd project3
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv

   # Windows (PowerShell / CMD)
   venv\Scripts\activate

   # macOS / Linux
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure your `.env` file:**
   Copy `.env.example` to `.env` and insert your Google Gemini API key (get one from [Google AI Studio](https://aistudio.google.com/)):
   ```bash
   # Windows (PowerShell)
   Copy-Item .env.example .env

   # macOS / Linux
   cp .env.example .env
   ```
   Then edit `.env`:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key_here
   ```

5. **Run the application:**
   ```bash
   python app.py
   ```

6. **Open RoastHub in your browser:**
   Navigate to [http://localhost:5000](http://localhost:5000).

## API Reference

### `POST /api/roast`

**Request Body:**
```json
{
  "username": "torvalds",
  "intensity": "spicy"
}
```

- `username` *(string, required)*: Public GitHub username.
- `intensity` *(string, optional)*: `"mild"`, `"spicy"`, or `"brutal"` (defaults to `"spicy"`).

**Success Response (`200 OK`):**
```json
{
  "github": {
    "username": "torvalds",
    "display_name": "Linus Torvalds",
    "avatar_url": "https://avatars.githubusercontent.com/u/1024025?v=4",
    "profile_url": "https://github.com/torvalds",
    "bio": "",
    "public_repos": 8,
    "followers": 220000,
    "following": 0,
    "total_stars": 180000,
    "top_language": "C",
    "top_languages": ["C", "Shell"],
    "repos": []
  },
  "roast": {
    "headline": "Kernel Dictator Energy Only",
    "roast": "...",
    "archetype": "Zero-Following Legend",
    "aura_score": 98,
    "intensity": "spicy"
  }
}
```
