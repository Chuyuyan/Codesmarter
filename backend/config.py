import os
from dotenv import load_dotenv

# Load .env
load_dotenv()

# === LLM configuration ===
# Provider: "deepseek", "openai", "anthropic", "qwen", etc.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "deepseek")

# DeepSeek Configuration
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# OpenAI Configuration
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL    = os.getenv("OPENAI_MODEL", "gpt-4")

# Anthropic Configuration
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-sonnet-20240229")

# Qwen Configuration
QWEN_API_KEY = os.getenv("QWEN_API_KEY", "")
QWEN_BASE_URL = os.getenv("QWEN_BASE_URL", "")
QWEN_MODEL = os.getenv("QWEN_MODEL", "qwen2.5-coder-7b-instruct")

# Default model for current provider
def get_default_model(provider):
    if provider == "deepseek":
        return DEEPSEEK_MODEL
    elif provider == "openai":
        return OPENAI_MODEL
    elif provider == "anthropic":
        return ANTHROPIC_MODEL
    elif provider == "qwen":
        return QWEN_MODEL
    return DEEPSEEK_MODEL

# Get default model based on provider, or use explicit LLM_MODEL env var
LLM_MODEL = os.getenv("LLM_MODEL") or get_default_model(LLM_PROVIDER)

# === Retrieval parameters (defaults) ===
CHUNK_LINES = 120
TOP_K_RG    = 60           # rg lines kept; many collapse into the same chunk
TOP_K_EMB   = 40
TOP_K_FINAL = 6

# === Data paths ===
DATA_DIR = os.getenv("DATA_DIR", "data")

# === Server switches ===
# Kill switch for open registration. The hosted demo leaves it on; flip to
# false (fly secrets set REGISTRATION_ENABLED=false) to stop new signups
# without taking the server down.
REGISTRATION_ENABLED = os.getenv("REGISTRATION_ENABLED", "true").lower() in ("true", "1", "yes", "on")

# Comma-separated list of allowed CORS origins, or "*" (the default) for any.
# The web UI is served same-origin and the VS Code extension talks plain HTTP
# from Node (no CORS involved), so a deployment can pin this to its own origin.
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

# === Repository root allowlist ===
# Endpoints that accept a filesystem path from the client (/index_repo,
# /generate_project, /generate_repo) will register any directory the server
# can read. On a personal machine that is the point of the tool; on a shared
# deployment it would let any authenticated user read the server's files.
# Set ALLOWED_REPO_ROOTS to restrict those endpoints to paths under the given
# directories (os.pathsep-separated, ':' on Unix). Unset = unrestricted, the
# right default for single-user local use. DATA_DIR is always implicitly
# allowed, so server-managed clones and uploads keep working either way.
ALLOWED_REPO_ROOTS = [
    r.strip() for r in os.getenv("ALLOWED_REPO_ROOTS", "").split(os.pathsep)
    if r.strip()
]

# === Privacy Mode Configuration ===
# When enabled, no code will be stored in indexes or caches
# Set PRIVACY_MODE=true in .env to enable
PRIVACY_MODE = os.getenv("PRIVACY_MODE", "false").lower() in ("true", "1", "yes", "on")

# === File filtering ===
# Default ignore patterns for indexing (similar to .gitignore)
DEFAULT_IGNORE_PATTERNS = [
    # Dependencies
    "node_modules/",
    "__pycache__/",
    ".venv/",
    "venv/",
    "env/",
    ".env",
    
    # Build artifacts
    ".next/",
    "dist/",
    "build/",
    "out/",
    ".nuxt/",
    ".output/",
    "target/",
    "bin/",
    "obj/",
    
    # Version control
    ".git/",
    ".svn/",
    ".hg/",
    
    # IDE/Editor
    ".vscode/",
    ".idea/",
    "*.swp",
    "*.swo",
    "*~",
    
    # OS files
    ".DS_Store",
    "Thumbs.db",
    
    # Logs and temp files
    "*.log",
    "*.tmp",
    ".cache/",
    "tmp/",
    "temp/",
    
    # Package manager
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "Pipfile.lock",
    
    # Coverage and test artifacts
    ".coverage",
    "coverage/",
    ".pytest_cache/",
    ".nyc_output/",
]
