import json
from typing import List, Dict, Any, Optional, Tuple
from anthropic import Anthropic
from loguru import logger

from .config import Repository, ReviewRule


class CodeReviewer:
    def __init__(self, anthropic_api_key: str):
        self.client = Anthropic(api_key=anthropic_api_key)
        self.model = "claude-3-5-sonnet-20241022"

    async def analyze_pr(
        self,
        pr_context: Dict[str, Any],
        files: List[Dict[str, Any]],
        repository: Repository,
        diff: str,
    ) -> Dict[str, Any]:
        logger.info(f"Analyzing PR #{pr_context['number']}: {pr_context['title']}")
        
        system_prompt = self._build_system_prompt(repository)
        user_prompt = self._build_user_prompt(pr_context, files, diff)
        
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4000,
                temperature=0.3,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            
            content = response.content[0].text
            
            # Try to extract JSON from the response if it's wrapped in markdown
            if "```json" in content:
                json_start = content.find("```json") + 7
                json_end = content.find("```", json_start)
                if json_end > json_start:
                    content = content[json_start:json_end].strip()
            
            try:
                result = json.loads(content)
                # Validate required fields
                if not isinstance(result, dict):
                    raise ValueError("Response is not a dictionary")
                if "overall_feedback" not in result:
                    result["overall_feedback"] = "Review completed"
                if "review_status" not in result:
                    result["review_status"] = "COMMENT"
                if "comments" not in result:
                    result["comments"] = []
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"Failed to parse Claude response as JSON: {e}")
                logger.debug(f"Response content: {content[:500]}...")
                result = self._parse_text_response(content)
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing PR: {str(e)}")
            return {
                "overall_feedback": f"Error analyzing PR: {str(e)}",
                "comments": [],
                "review_status": "COMMENT"
            }

    def _build_system_prompt(self, repository: Repository) -> str:
        rules_text = ""
        if repository.review_config.review_rules:
            rules_text = "\n\nReview Rules to Follow:\n"
            for rule in repository.review_config.review_rules:
                rules_text += f"- {rule.name} ({rule.priority}): {rule.description}\n"

        return f"""You are an expert code reviewer analyzing pull requests. 
Your goal is to provide constructive, actionable feedback that improves code quality.

Focus on:
1. Security vulnerabilities and potential bugs
2. Performance issues and optimization opportunities
3. Code clarity and maintainability
4. Best practices for the programming language used
5. Potential edge cases{rules_text}

When suggesting code changes:
- Provide specific, implementable suggestions
- Include the exact code that should replace the problematic code
- Explain why the change is beneficial

Respond with a JSON object containing:
{{
    "overall_feedback": "A brief summary of the PR quality and main points",
    "review_status": "APPROVE" | "REQUEST_CHANGES" | "COMMENT",
    "comments": [
        {{
            "path": "file/path.py",
            "line": 42,
            "side": "RIGHT",
            "body": "Explanation of the issue",
            "suggestion": {{
                "original": "original code line(s)",
                "suggested": "suggested code line(s)",
                "explanation": "Why this change improves the code"
            }}
        }}
    ]
}}

Only include suggestions where you have specific improvements. 
For multi-line suggestions, include start_line and start_side fields."""

    def _build_user_prompt(
        self, pr_context: Dict[str, Any], files: List[Dict[str, Any]], diff: str
    ) -> str:
        files_summary = "\n".join([
            f"- {f['filename']}: +{f['additions']} -{f['deletions']} ({f['status']})"
            for f in files[:20]
        ])
        
        if len(files) > 20:
            files_summary += f"\n... and {len(files) - 20} more files"

        return f"""Please review this pull request:

PR Title: {pr_context['title']}
PR Description: {pr_context['body']}
Author: {pr_context['author']}
Base Branch: {pr_context['base_branch']} <- Head Branch: {pr_context['head_branch']}

Files Changed ({len(files)} files):
{files_summary}

Total Changes: +{pr_context['additions']} -{pr_context['deletions']}

Here is the diff to review:

```diff
{diff[:50000]}
```

Please analyze this PR and provide detailed feedback with specific code suggestions where applicable."""

    def _parse_text_response(self, text: str) -> Dict[str, Any]:
        return {
            "overall_feedback": text,
            "comments": [],
            "review_status": "COMMENT"
        }

    def format_review_comment(self, comment: Dict[str, Any]) -> Dict[str, Any]:
        try:
            formatted_comment = {
                "path": comment.get("path", ""),
                "body": comment.get("body", ""),
            }
            
            if not formatted_comment["path"] or not formatted_comment["body"]:
                logger.warning(f"Comment missing required fields: {comment}")
                return {}
            
            if "line" in comment:
                formatted_comment["line"] = comment["line"]
                formatted_comment["side"] = comment.get("side", "RIGHT")
            
            if "suggestion" in comment and comment["suggestion"]:
                suggestion = comment["suggestion"]
                formatted_comment["body"] = self._format_suggestion(
                    suggestion.get("explanation", ""),
                    suggestion.get("original", ""),
                    suggestion.get("suggested", "")
                )
            
            if "start_line" in comment:
                formatted_comment["start_line"] = comment["start_line"]
                formatted_comment["start_side"] = comment.get("start_side", "RIGHT")
            
            return formatted_comment
        except Exception as e:
            logger.error(f"Error formatting comment: {e}, comment: {comment}")
            return {}

    def _format_suggestion(
        self, explanation: str, original: str, suggested: str
    ) -> str:
        if not suggested:
            return explanation
            
        return f"""{explanation}

```suggestion
{suggested}
```"""