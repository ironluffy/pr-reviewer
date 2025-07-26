from typing import List, Dict, Any, Optional
from loguru import logger


class CommentBuilder:
    def __init__(self):
        self.footer = "\n\n---\n*🤖 Reviewed by [PR-Reviewer](https://github.com/your-org/pr-reviewer) powered by Claude AI*"

    def build_review_body(self, overall_feedback: str, stats: Optional[Dict[str, int]] = None) -> str:
        body = f"## 🔍 Pull Request Review\n\n{overall_feedback}"
        
        if stats:
            body += "\n\n### 📊 Review Summary\n"
            if stats.get("suggestions", 0) > 0:
                body += f"- 💡 **{stats['suggestions']}** code suggestions\n"
            if stats.get("issues", 0) > 0:
                body += f"- ⚠️  **{stats['issues']}** potential issues found\n"
            if stats.get("improvements", 0) > 0:
                body += f"- ✨ **{stats['improvements']}** improvement opportunities\n"
        
        body += self.footer
        return body

    def build_inline_comment(
        self,
        explanation: str,
        suggestion: Optional[Dict[str, str]] = None,
        severity: str = "info"
    ) -> str:
        severity_icons = {
            "error": "🚨",
            "warning": "⚠️",
            "info": "💡",
            "praise": "✅"
        }
        
        icon = severity_icons.get(severity, "💡")
        comment = f"{icon} {explanation}"
        
        if suggestion and suggestion.get("suggested"):
            comment += f"\n\n{self._format_suggestion(suggestion['suggested'])}"
        
        return comment

    def _format_suggestion(self, suggested_code: str) -> str:
        return f"""```suggestion
{suggested_code}
```"""

    def filter_comments(
        self,
        comments: List[Dict[str, Any]],
        max_comments: int = 30
    ) -> List[Dict[str, Any]]:
        if len(comments) <= max_comments:
            return comments
        
        priority_order = {"error": 0, "warning": 1, "info": 2, "praise": 3}
        
        sorted_comments = sorted(
            comments,
            key=lambda c: (
                priority_order.get(c.get("severity", "info"), 2),
                -len(c.get("body", ""))
            )
        )
        
        filtered = sorted_comments[:max_comments]
        logger.info(f"Filtered {len(comments)} comments down to {len(filtered)}")
        
        return filtered

    def group_comments_by_file(
        self, comments: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        grouped = {}
        for comment in comments:
            path = comment.get("path", "unknown")
            if path not in grouped:
                grouped[path] = []
            grouped[path].append(comment)
        
        for path in grouped:
            grouped[path].sort(key=lambda c: c.get("line", 0))
        
        return grouped

    def validate_comment(self, comment: Dict[str, Any]) -> bool:
        required_fields = ["path", "body"]
        for field in required_fields:
            if field not in comment or not comment[field]:
                logger.warning(f"Comment missing required field: {field}")
                return False
        
        if "line" in comment:
            if not isinstance(comment["line"], int) or comment["line"] < 1:
                logger.warning(f"Invalid line number: {comment['line']}")
                return False
        
        return True

    def prepare_comments_for_api(
        self, comments: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        api_comments = []
        
        for comment in comments:
            if not self.validate_comment(comment):
                continue
            
            api_comment = {
                "path": comment["path"],
                "body": comment["body"]
            }
            
            if "line" in comment:
                api_comment["line"] = comment["line"]
                api_comment["side"] = comment.get("side", "RIGHT")
            elif "position" in comment:
                api_comment["position"] = comment["position"]
            
            if "start_line" in comment:
                api_comment["start_line"] = comment["start_line"]
                api_comment["start_side"] = comment.get("start_side", "RIGHT")
            
            api_comments.append(api_comment)
        
        return api_comments