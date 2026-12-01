"""
App-wide settings kept in one place, so the UI, the download
script and the installer all agree on the model and app name.
"""

APP_NAME = "AI Desktop Assistant"

APP_VERSION = "1.1.0"

# Qwen3 can reason before answering (inside <think> tags) and
# accepts /think and /no_think to switch that on or off per message.
MODEL_REPO = "Qwen/Qwen3-4B-GGUF"

MODEL_FILENAME = "Qwen3-4B-Q4_K_M.gguf"

CONTEXT_SIZE = 8192
