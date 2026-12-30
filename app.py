from collections import Counter
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
import requests

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"
GITHUB_TIMEOUT_SECONDS = 10
GITHUB_USERNAME_PATTERN = re.compile(
    r"^[a-zA-Z0-9](?:[a-zA-Z0-9]|-(?=[a-zA-Z0-9])){0,38}$"
)
GEMINI_MODEL = "gemini-2.5-flash"

INTENSITY_PROFILES: dict[str, dict[str, str]] = {
    "mild": {
        "label": "Mild",
        "tone": (
            "Keep the roast warm, playful, and lighthearted. Tease their coding "
            "habits like a friendly teammate over coffee while still landing sharp jokes."
        ),
    },
    "spicy": {
        "label": "Spicy",
        "tone": (
            "Deliver a sharp, witty, sarcastic developer roast. Mock abandoned side "
            "projects, buzzword bios, odd follower ratios, or language choices with "
            "clever tech-Twitter energy."
        ),
    },
    "brutal": {
        "label": "Brutal",
        "tone": (
            "Go full comedy-central roast mode: mercilessly funny, dramatic, and "
            "savage about their public repos, empty descriptions, fork habits, and "
            "stats. Keep all jokes strictly focused on their public developer profile "
            "and coding persona—never use slurs, hate speech, or personal attacks."
        ),
    },
}


class RoastSchema(BaseModel):
    headline: str = Field(
        description="A punchy 3 to 6 word roast title."
    )
    roast: str = Field(
        description=(
            "A witty 3 to 4 sentence roast referencing their actual repos, "
            "languages, bio, or follower ratio."
        )
    )
    archetype: str = Field(
        description=(
            "A funny 2 to 4 word developer title such as "
            "'Tutorial Hell Survivor' or 'Commit-Once Legend'."
        )
    )
    aura_score: int = Field(
        ge=1,
        le=100,
        description="An integer developer aura score from 1 to 100.",
    )


class AppAPIError(Exception):
    """Structured error carrying an HTTP status code for clean JSON responses."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _build_github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "RoastHub-AI-GitHub-Roaster/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    github_token = os.getenv("GITHUB_TOKEN", "").strip()
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"
    return headers


def _format_rate_limit_message(response: requests.Response) -> str:
    reset_header = response.headers.get("X-RateLimit-Reset")
    if reset_header and reset_header.isdigit():
        reset_dt = datetime.fromtimestamp(int(reset_header), tz=timezone.utc)
        now = datetime.now(tz=timezone.utc)
        wait_seconds = max(0, int((reset_dt - now).total_seconds()))
        wait_minutes = max(1, (wait_seconds + 59) // 60)
        return (
            f"GitHub API rate limit exceeded. Please try again in about "
            f"{wait_minutes} minute{'s' if wait_minutes != 1 else ''}."
        )
    return "GitHub API rate limit exceeded. Please wait a bit and try again."


def _github_get_json(url: str, username: str) -> Any:
    try:
        response = requests.get(
            url,
            headers=_build_github_headers(),
            timeout=GITHUB_TIMEOUT_SECONDS,
        )
    except requests.exceptions.Timeout as exc:
        raise AppAPIError(
            "GitHub took too long to respond. Please try again in a moment.",
            status_code=504,
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise AppAPIError(
            "Could not reach the GitHub API. Check your internet connection.",
            status_code=502,
        ) from exc

    if response.status_code == 404:
        raise AppAPIError(
            f"GitHub user '{username}' was not found. Double-check the username and try again.",
            status_code=404,
        )

    if response.status_code in (403, 429):
        remaining = response.headers.get("X-RateLimit-Remaining")
        body_text = response.text.lower()
        if remaining == "0" or "rate limit" in body_text or response.status_code == 429:
            raise AppAPIError(
                _format_rate_limit_message(response),
                status_code=429,
            )
        raise AppAPIError(
            "GitHub rejected the request. Please try again shortly.",
            status_code=502,
        )

    if not response.ok:
        raise AppAPIError(
            f"GitHub API returned an unexpected status ({response.status_code}).",
            status_code=502,
        )

    try:
        return response.json()
    except ValueError as exc:
        raise AppAPIError(
            "Received invalid JSON from GitHub API.",
            status_code=502,
        ) from exc


def fetch_github_profile(username: str) -> dict[str, Any]:
    """Fetch public profile and latest 10 updated repos for a GitHub user."""
    profile_url = f"{GITHUB_API_BASE}/users/{username}"
    repos_url = (
        f"{GITHUB_API_BASE}/users/{username}/repos?sort=updated&per_page=10"
    )

    profile = _github_get_json(profile_url, username)
    repos_raw = _github_get_json(repos_url, username)
    if not isinstance(profile, dict) or not isinstance(repos_raw, list):
        raise AppAPIError(
            "Unexpected payload format returned by GitHub API.",
            status_code=502,
        )

    language_counts: Counter[str] = Counter()
    language_stars: Counter[str] = Counter()
    total_stars = 0
    repos_summary: list[dict[str, Any]] = []

    for repo in repos_raw[:10]:
        if not isinstance(repo, dict):
            continue
        stars = int(repo.get("stargazers_count") or 0)
        forks = int(repo.get("forks_count") or 0)
        language = (repo.get("language") or "").strip()
        total_stars += stars
        if language:
            language_counts[language] += 1
            language_stars[language] += stars

        repos_summary.append(
            {
                "name": repo.get("name") or "unnamed-repo",
                "description": (repo.get("description") or "").strip(),
                "language": language or "Unknown",
                "stars": stars,
                "forks": forks,
                "is_fork": bool(repo.get("fork")),
                "updated_at": repo.get("updated_at") or "",
            }
        )

    sorted_languages = sorted(
        language_counts.keys(),
        key=lambda lang: (language_counts[lang], language_stars[lang], lang),
        reverse=True,
    )

    resolved_username = profile.get("login") or username
    return {
        "username": resolved_username,
        "display_name": (profile.get("name") or "").strip() or resolved_username,
        "avatar_url": profile.get("avatar_url") or "",
        "profile_url": profile.get("html_url")
        or f"https://github.com/{resolved_username}",
        "bio": (profile.get("bio") or "").strip(),
        "company": (profile.get("company") or "").strip(),
        "location": (profile.get("location") or "").strip(),
        "account_type": profile.get("type") or "User",
        "public_repos": int(profile.get("public_repos") or 0),
        "followers": int(profile.get("followers") or 0),
        "following": int(profile.get("following") or 0),
        "created_at": profile.get("created_at") or "",
        "total_stars": total_stars,
        "top_language": sorted_languages[0] if sorted_languages else "None",
        "top_languages": sorted_languages[:5],
        "repos": repos_summary,
    }


def _get_gemini_api_key() -> str:
    # Re-read .env if key isn't already present so newly added keys work immediately.
    if not os.getenv("GEMINI_API_KEY"):
        load_dotenv(dotenv_path=ENV_PATH, override=False)

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise AppAPIError(
            "GEMINI_API_KEY is missing or still set to the placeholder value. "
            "Add your Gemini API key to the .env file and try again.",
            status_code=500,
        )
    return api_key


def _build_roast_prompt(stats: dict[str, Any], intensity: str) -> str:
    intensity_meta = INTENSITY_PROFILES[intensity]
    repos_lines = []
    for idx, repo in enumerate(stats["repos"], start=1):
        desc = repo["description"] or "No description provided"
        fork_tag = " [FORK]" if repo["is_fork"] else ""
        repos_lines.append(
            f"{idx}. {repo['name']}{fork_tag} | Lang: {repo['language']} | "
            f"Stars: {repo['stars']} | Forks: {repo['forks']} | Desc: {desc}"
        )

    repos_block = "\n".join(repos_lines) if repos_lines else "No public repositories found."
    top_langs = ", ".join(stats["top_languages"]) if stats["top_languages"] else "None detected"
    followers = stats["followers"]
    following = stats["following"]
    ratio_note = (
        f"{followers}:{following}"
        if following > 0
        else f"{followers}:0"
    )

    return f"""Roast this GitHub developer based strictly on the real profile data below.

Intensity Level: {intensity_meta['label']} ({intensity})
Tone Guidance: {intensity_meta['tone']}

GitHub Profile Summary:
- Username: @{stats['username']}
- Display Name: {stats['display_name']}
- Account Type: {stats['account_type']}
- Bio: {stats['bio'] or 'Empty (no bio set)'}
- Company: {stats['company'] or 'None listed'}
- Location: {stats['location'] or 'None listed'}
- Account Created: {stats['created_at'] or 'Unknown'}
- Public Repos: {stats['public_repos']}
- Followers: {followers}
- Following: {following} (Follower-to-Following Ratio: {ratio_note})
- Total Stars (across latest 10 updated repos): {stats['total_stars']}
- Top Programming Languages: {top_langs}

Latest 10 Updated Public Repositories:
{repos_block}

Output Requirements (return strictly valid JSON matching the schema):
1. headline: A punchy 3 to 6 word roast title.
2. roast: A witty 3 to 4 sentence roast referencing specific real details from their repos, languages, bio, empty fields, star count, or follower ratio. Do not invent fake repo names or fabricated stats.
3. archetype: A funny 2 to 4 word developer title (e.g., "Tutorial Hell Survivor", "Commit-Once Legend").
4. aura_score: An integer from 1 to 100 reflecting their comedic developer aura.
"""


def _parse_roast_payload(response: Any) -> dict[str, Any]:
    parsed_data: dict[str, Any] | None = None

    if getattr(response, "parsed", None) is not None:
        parsed_obj = response.parsed
        if isinstance(parsed_obj, BaseModel):
            parsed_data = parsed_obj.model_dump()
        elif isinstance(parsed_obj, dict):
            parsed_data = parsed_obj

    if parsed_data is None:
        raw_text = (getattr(response, "text", None) or "").strip()
        if raw_text.startswith("```"):
            raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
            raw_text = re.sub(r"\s*```$", "", raw_text)
        try:
            loaded = json.loads(raw_text)
        except ValueError as exc:
            raise AppAPIError(
                "Gemini returned an unreadable response format. Please try again.",
                status_code=502,
            ) from exc
        if not isinstance(loaded, dict):
            raise AppAPIError(
                "Gemini returned an unexpected JSON structure. Please try again.",
                status_code=502,
            )
        parsed_data = loaded

    headline = str(parsed_data.get("headline") or "").strip()
    roast_text = str(parsed_data.get("roast") or "").strip()
    archetype = str(parsed_data.get("archetype") or "").strip()

    try:
        aura_score = int(parsed_data.get("aura_score", 50))
    except (TypeError, ValueError):
        aura_score = 50
    aura_score = max(1, min(100, aura_score))

    if not headline or not roast_text or not archetype:
        raise AppAPIError(
            "Gemini returned an incomplete roast response. Please try again.",
            status_code=502,
        )

    return {
        "headline": headline,
        "roast": roast_text,
        "archetype": archetype,
        "aura_score": aura_score,
    }


def generate_roast(stats: dict[str, Any], intensity: str, api_key: str) -> dict[str, Any]:
    """Call Gemini 2.5 Flash to generate a structured JSON roast."""
    client = genai.Client(api_key=api_key)
    prompt = _build_roast_prompt(stats, intensity)

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "You are RoastHub, a sharp-witted senior developer comedian. "
                    "Always ground jokes in the exact GitHub metrics and repositories provided, "
                    "and return strictly valid JSON conforming to the schema."
                ),
                response_mime_type="application/json",
                response_schema=RoastSchema,
                temperature=0.9,
            ),
        )
    except Exception as exc:
        err_msg = str(exc)
        err_lower = err_msg.lower()
        status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        logger.exception("Gemini API request failed")

        if (
            status_code in (401, 403)
            or "api key not valid" in err_lower
            or "api_key_invalid" in err_lower
            or "permission denied" in err_lower
        ):
            raise AppAPIError(
                "Gemini API authentication failed. Verify that GEMINI_API_KEY in .env is valid.",
                status_code=401,
            ) from exc

        if status_code == 429 or "resource_exhausted" in err_lower or "quota" in err_lower:
            raise AppAPIError(
                "Gemini API rate limit or quota exceeded. Please wait a moment and try again.",
                status_code=429,
            ) from exc

        raise AppAPIError(
            "Failed to generate roast from Gemini API. Please try again shortly.",
            status_code=502,
        ) from exc

    roast_payload = _parse_roast_payload(response)
    roast_payload["intensity"] = intensity
    return roast_payload


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/roast")
def roast_profile():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_username = str(payload.get("username") or "").strip().lstrip("@")
    if not raw_username or not GITHUB_USERNAME_PATTERN.match(raw_username):
        return (
            jsonify(
                {
                    "error": (
                        "Please enter a valid GitHub username "
                        "(1-39 alphanumeric characters or single hyphens)."
                    )
                }
            ),
            400,
        )

    intensity = str(payload.get("intensity") or "spicy").strip().lower()
    if intensity not in INTENSITY_PROFILES:
        return (
            jsonify(
                {
                    "error": (
                        "Invalid intensity level. Choose one of: mild, spicy, or brutal."
                    )
                }
            ),
            400,
        )

    try:
        github_stats = fetch_github_profile(raw_username)
        gemini_api_key = _get_gemini_api_key()
        ai_roast = generate_roast(github_stats, intensity, gemini_api_key)
    except AppAPIError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except Exception:
        logger.exception("Unhandled error in /api/roast")
        return (
            jsonify({"error": "An unexpected server error occurred. Please try again."}),
            500,
        )

    return jsonify({"github": github_stats, "roast": ai_roast}), 200


@app.errorhandler(404)
def handle_not_found(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "API endpoint not found."}), 404
    return error, 404


@app.errorhandler(405)
def handle_method_not_allowed(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "HTTP method not allowed on this endpoint."}), 405
    return error, 405


if __name__ == "__main__":
    debug_enabled = os.getenv("FLASK_DEBUG", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    app.run(host="0.0.0.0", port=5000, debug=debug_enabled)
