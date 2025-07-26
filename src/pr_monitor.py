import asyncio
from typing import List, Set, Optional, Dict
from datetime import datetime, timedelta, timezone
from loguru import logger
from github import PullRequest

from .config import Config, Repository
from .github_client import GitHubClient


class PRMonitor:
    def __init__(self, github_client: GitHubClient, config: Config):
        self.github_client = github_client
        self.config = config
        self.processed_prs: Set[str] = set()
        self._last_check_time: Dict[str, datetime] = {}

    async def monitor_repositories(self, callback):
        logger.info(f"Starting PR monitoring for {len(self.config.repositories)} repositories")
        
        while True:
            tasks = []
            for repo in self.config.repositories:
                if repo.review_config.enabled:
                    task = self._check_repository(repo, callback)
                    tasks.append(task)
            
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            
            await asyncio.sleep(self.config.global_config.polling_interval)

    async def _check_repository(self, repo: Repository, callback):
        try:
            logger.debug(f"Checking repository: {repo.full_name}")
            
            github_repo = self.github_client.get_repo(repo.owner, repo.name)
            prs = self.github_client.get_pull_requests(
                github_repo,
                state="open",
                include_drafts=repo.review_config.review_draft_prs
            )
            
            for pr in prs:
                pr_key = f"{repo.full_name}#{pr.number}"
                
                if pr_key in self.processed_prs:
                    continue
                
                if self._should_review_pr(repo, pr):
                    logger.info(f"New PR found for review: {pr_key} - {pr.title}")
                    await callback(repo, pr)
                    self.processed_prs.add(pr_key)
                    
        except Exception as e:
            logger.error(f"Error checking repository {repo.full_name}: {str(e)}")

    def _should_review_pr(self, repo: Repository, pr: PullRequest.PullRequest) -> bool:
        if not repo.review_config.enabled:
            return False
        
        if pr.draft and not repo.review_config.review_draft_prs:
            return False
        
        if repo.review_config.auto_approve_dependabot and pr.user.login == "dependabot[bot]":
            return False
        
        bot_username = self.github_client.github.get_user().login
        if self.github_client.has_bot_reviewed(pr, bot_username):
            logger.debug(f"PR {pr.number} already reviewed by bot")
            return False
        
        last_check_key = f"{repo.full_name}"
        last_check = self._last_check_time.get(last_check_key)
        
        if last_check and pr.created_at < last_check:
            return False
        
        self._last_check_time[last_check_key] = datetime.now(timezone.utc)
        
        return True

    def mark_pr_processed(self, repo: Repository, pr_number: int):
        pr_key = f"{repo.full_name}#{pr_number}"
        self.processed_prs.add(pr_key)

    def reset_processed_prs(self):
        self.processed_prs.clear()
        logger.info("Reset processed PRs cache")