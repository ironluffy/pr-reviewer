from typing import List, Dict, Any, Optional, Tuple
from github import Github, PullRequest, Repository as GithubRepo
from github.PullRequestReview import PullRequestReview
from github.PullRequestComment import PullRequestComment
from loguru import logger
import time


class GitHubClient:
    def __init__(self, token: str):
        self.github = Github(token)
        self._rate_limit_threshold = 100

    def get_repo(self, owner: str, name: str) -> GithubRepo:
        return self.github.get_repo(f"{owner}/{name}")

    def get_pull_requests(
        self, repo: GithubRepo, state: str = "open", include_drafts: bool = False
    ) -> List[PullRequest.PullRequest]:
        prs = []
        for pr in repo.get_pulls(state=state):
            if not include_drafts and pr.draft:
                continue
            prs.append(pr)
        return prs

    def get_pr_diff(self, pr: PullRequest.PullRequest) -> str:
        self._check_rate_limit()
        
        headers = {"Accept": "application/vnd.github.v3.diff"}
        response = pr._requester.requestJson(
            "GET", pr.url, headers=headers, input=None
        )
        return response[2]

    def get_pr_files(self, pr: PullRequest.PullRequest) -> List[Dict[str, Any]]:
        files = []
        for file in pr.get_files():
            files.append({
                "filename": file.filename,
                "status": file.status,
                "additions": file.additions,
                "deletions": file.deletions,
                "changes": file.changes,
                "patch": file.patch if hasattr(file, "patch") else None,
            })
        return files

    def create_review(
        self,
        pr: PullRequest.PullRequest,
        body: str,
        event: str = "COMMENT",
        comments: Optional[List[Dict[str, Any]]] = None,
    ) -> PullRequestReview:
        self._check_rate_limit()
        
        review_comments = []
        if comments:
            for comment in comments:
                review_comment = {
                    "path": comment["path"],
                    "body": comment["body"],
                }
                
                if "position" in comment:
                    review_comment["position"] = comment["position"]
                elif "line" in comment:
                    review_comment["line"] = comment["line"]
                    if "side" in comment:
                        review_comment["side"] = comment["side"]
                
                if "start_line" in comment:
                    review_comment["start_line"] = comment["start_line"]
                    if "start_side" in comment:
                        review_comment["start_side"] = comment["start_side"]
                
                review_comments.append(review_comment)
        
        commit = pr.get_commits().reversed[0]
        
        return pr.create_review(
            commit=commit,
            body=body,
            event=event,
            comments=review_comments if review_comments else None,
        )

    def create_review_comment(
        self,
        pr: PullRequest.PullRequest,
        body: str,
        commit: Any,
        path: str,
        line: int,
        side: str = "RIGHT",
    ) -> PullRequestComment:
        self._check_rate_limit()
        
        return pr.create_review_comment(
            body=body,
            commit=commit,
            path=path,
            line=line,
            side=side,
        )

    def has_bot_reviewed(self, pr: PullRequest.PullRequest, bot_username: str) -> bool:
        for review in pr.get_reviews():
            if review.user.login == bot_username:
                return True
        return False

    def get_pr_context(self, pr: PullRequest.PullRequest) -> Dict[str, Any]:
        return {
            "number": pr.number,
            "title": pr.title,
            "body": pr.body or "",
            "author": pr.user.login,
            "created_at": pr.created_at,
            "updated_at": pr.updated_at,
            "base_branch": pr.base.ref,
            "head_branch": pr.head.ref,
            "labels": [label.name for label in pr.labels],
            "is_draft": pr.draft,
            "changed_files": pr.changed_files,
            "additions": pr.additions,
            "deletions": pr.deletions,
        }

    def _check_rate_limit(self):
        rate_limit = self.github.get_rate_limit()
        core_remaining = rate_limit.core.remaining
        
        if core_remaining < self._rate_limit_threshold:
            reset_timestamp = rate_limit.core.reset.timestamp()
            sleep_time = reset_timestamp - time.time() + 10
            
            if sleep_time > 0:
                logger.warning(
                    f"Rate limit low ({core_remaining} remaining). "
                    f"Sleeping for {sleep_time:.0f} seconds..."
                )
                time.sleep(sleep_time)

    def format_suggestion_comment(
        self, original_code: str, suggested_code: str, explanation: str
    ) -> str:
        return f"""{explanation}

```suggestion
{suggested_code}
```"""