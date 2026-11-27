import json
from pathlib import Path

CHECKS = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))
CHECK_CHOICES = [(key, item["label"]) for key, item in CHECKS.items()]
