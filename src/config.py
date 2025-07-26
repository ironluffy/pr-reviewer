import os
from pathlib import Path
from typing import List, Dict, Any, Optional
import yaml
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()


class ReviewRule(BaseModel):
    name: str
    description: str
    priority: str = "medium"


class ReviewConfig(BaseModel):
    enabled: bool = True
    review_draft_prs: bool = False
    auto_approve_dependabot: bool = False
    ignore_paths: List[str] = Field(default_factory=list)
    review_rules: List[ReviewRule] = Field(default_factory=list)


class Repository(BaseModel):
    owner: str
    name: str
    review_config: ReviewConfig = Field(default_factory=ReviewConfig)

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


class GlobalConfig(BaseModel):
    max_files_per_review: int = 50
    max_diff_size: int = 10000
    review_batch_size: int = 5
    polling_interval: int = 300


class Config:
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or os.getenv(
            "CONFIG_PATH", "config/repositories.yaml"
        )
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
        self.webhook_secret = os.getenv("WEBHOOK_SECRET")
        self.log_level = os.getenv("LOG_LEVEL", "INFO")
        
        if not self.github_token:
            raise ValueError("GITHUB_TOKEN environment variable is required")
        if not self.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is required")
        
        self._load_config()

    def _load_config(self):
        config_file = Path(self.config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        with open(config_file, "r") as f:
            data = yaml.safe_load(f)
        
        self.repositories = [
            Repository(**repo) for repo in data.get("repositories", [])
        ]
        self.global_config = GlobalConfig(**data.get("global_config", {}))

    def get_repository(self, owner: str, name: str) -> Optional[Repository]:
        for repo in self.repositories:
            if repo.owner == owner and repo.name == name:
                return repo
        return None

    def is_path_ignored(self, repo: Repository, file_path: str) -> bool:
        import fnmatch
        
        for pattern in repo.review_config.ignore_paths:
            if fnmatch.fnmatch(file_path, pattern):
                return True
        return False