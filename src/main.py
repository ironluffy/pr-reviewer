import asyncio
import sys
from typing import Optional, Dict, Any
import click
from loguru import logger
from github import PullRequest

from .config import Config, Repository
from .github_client import GitHubClient
from .pr_monitor import PRMonitor
from .code_reviewer import CodeReviewer
from .comment_builder import CommentBuilder


class PRReviewerApp:
    def __init__(self, config_path: Optional[str] = None):
        self.config = Config(config_path)
        self._setup_logging()
        
        self.github_client = GitHubClient(self.config.github_token)
        self.pr_monitor = PRMonitor(self.github_client, self.config)
        self.code_reviewer = CodeReviewer(self.config.anthropic_api_key)
        self.comment_builder = CommentBuilder()

    def _setup_logging(self):
        logger.remove()
        logger.add(
            sys.stderr,
            level=self.config.log_level,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
        )
        logger.add("logs/pr_reviewer_{time}.log", rotation="1 day", retention="7 days")

    async def review_pr(self, repository: Repository, pr: PullRequest.PullRequest):
        try:
            logger.info(f"Starting review for PR #{pr.number} in {repository.full_name}")
            
            pr_context = self.github_client.get_pr_context(pr)
            files = self.github_client.get_pr_files(pr)
            
            files_to_review = []
            for file in files:
                if not self.config.is_path_ignored(repository, file["filename"]):
                    files_to_review.append(file)
            
            if not files_to_review:
                logger.info(f"No files to review in PR #{pr.number}")
                return
            
            if len(files_to_review) > self.config.global_config.max_files_per_review:
                logger.warning(
                    f"PR has {len(files_to_review)} files, limiting to "
                    f"{self.config.global_config.max_files_per_review}"
                )
                files_to_review = files_to_review[:self.config.global_config.max_files_per_review]
            
            diff = self.github_client.get_pr_diff(pr)
            
            if len(diff) > self.config.global_config.max_diff_size:
                logger.warning(f"Diff too large ({len(diff)} chars), truncating")
                diff = diff[:self.config.global_config.max_diff_size]
            
            review_result = await self.code_reviewer.analyze_pr(
                pr_context, files_to_review, repository, diff
            )
            
            if not review_result:
                logger.error("No review result returned from code reviewer")
                return
            
            self._post_review(repository, pr, review_result)
            
        except Exception as e:
            import traceback
            logger.error(f"Error reviewing PR #{pr.number}: {repr(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            error_msg = f"{type(e).__name__}: {str(e)}"
            self._post_error_comment(pr, error_msg)

    def _post_review(
        self,
        repository: Repository,
        pr: PullRequest.PullRequest,
        review_result: Dict[str, Any]
    ):
        try:
            overall_feedback = review_result.get("overall_feedback", "Review completed.")
            review_status = review_result.get("review_status", "COMMENT")
            comments = review_result.get("comments", [])
            
            formatted_comments = []
            for comment in comments:
                formatted = self.code_reviewer.format_review_comment(comment)
                if formatted and self.comment_builder.validate_comment(formatted):
                    formatted_comments.append(formatted)
            
            filtered_comments = self.comment_builder.filter_comments(formatted_comments)
            
            stats = {
                "suggestions": sum(1 for c in filtered_comments if "suggestion" in c.get("body", "")),
                "issues": sum(1 for c in comments if c.get("severity") in ["error", "warning"]),
                "improvements": sum(1 for c in comments if c.get("severity") == "info")
            }
            
            review_body = self.comment_builder.build_review_body(overall_feedback, stats)
            
            api_comments = self.comment_builder.prepare_comments_for_api(filtered_comments)
            
            # GitHub doesn't allow REQUEST_CHANGES on your own PR
            current_user = self.github_client.github.get_user().login
            if review_status == "REQUEST_CHANGES" and pr.user.login == current_user:
                logger.info("Changing review status from REQUEST_CHANGES to COMMENT (can't request changes on own PR)")
                review_status = "COMMENT"
            
            review = self.github_client.create_review(
                pr=pr,
                body=review_body,
                event=review_status,
                comments=api_comments if api_comments else None
            )
            
            logger.info(
                f"Posted review for PR #{pr.number}: {review_status} with "
                f"{len(api_comments)} comments"
            )
            
        except Exception as e:
            logger.error(f"Error posting review: {repr(e)}", exc_info=True)
            raise

    def _post_error_comment(self, pr: PullRequest.PullRequest, error: str):
        try:
            error_body = (
                "## ❌ Review Error\n\n"
                f"An error occurred while reviewing this PR:\n```\n{error}\n```\n"
                "Please check the logs for more details."
            )
            
            self.github_client.create_review(
                pr=pr,
                body=error_body + self.comment_builder.footer,
                event="COMMENT"
            )
        except Exception as e:
            logger.error(f"Failed to post error comment: {str(e)}")

    async def run(self):
        logger.info("Starting PR Reviewer")
        logger.info(f"Monitoring repositories: {[r.full_name for r in self.config.repositories]}")
        
        async def review_callback(repository: Repository, pr: PullRequest.PullRequest):
            await self.review_pr(repository, pr)
        
        try:
            await self.pr_monitor.monitor_repositories(review_callback)
        except KeyboardInterrupt:
            logger.info("Shutting down PR Reviewer")
        except Exception as e:
            logger.error(f"Fatal error: {str(e)}", exc_info=True)
            raise


@click.command()
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True),
    help="Path to configuration file",
    default="config/repositories.yaml"
)
@click.option(
    "--once",
    is_flag=True,
    help="Run once and exit (useful for testing)"
)
def main(config: str, once: bool):
    app = PRReviewerApp(config_path=config)
    
    if once:
        logger.info("Running in single-run mode")
        # Implementation for single run mode would go here
        return
    
    asyncio.run(app.run())


if __name__ == "__main__":
    main()