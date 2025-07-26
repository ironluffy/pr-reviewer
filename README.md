# PR Reviewer

An automated pull request reviewer powered by Claude AI that provides intelligent code reviews with inline suggestions.

## Features

- 🤖 **AI-Powered Reviews**: Uses Claude AI to analyze code changes
- 💡 **Inline Suggestions**: Provides GitHub-compatible code suggestions
- 🔍 **Smart Detection**: Monitors multiple repositories for new PRs
- ⚙️ **Configurable Rules**: Define custom review rules per repository
- 🚀 **Multiple Deployment Options**: Docker, GitHub Actions, or standalone

## Quick Start

### Prerequisites

- Python 3.11+
- GitHub Personal Access Token with `repo` and `write:discussion` permissions
- Anthropic API Key

### Installation

1. Clone the repository:
```bash
git clone https://github.com/your-org/pr-reviewer.git
cd pr-reviewer
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your tokens
```

4. Configure repositories:
```bash
cp config/repositories.example.yaml config/repositories.yaml
# Edit config/repositories.yaml with your repos
```

5. Run the reviewer:
```bash
python -m src.main
```

## Configuration

### Repository Configuration

Edit `config/repositories.yaml`:

```yaml
repositories:
  - owner: "your-org"
    name: "your-repo"
    review_config:
      enabled: true
      review_draft_prs: false
      ignore_paths:
        - "*.md"
        - "docs/**"
      review_rules:
        - name: "security"
          description: "Check for security vulnerabilities"
          priority: "high"
```

### Environment Variables

- `GITHUB_TOKEN`: GitHub Personal Access Token
- `ANTHROPIC_API_KEY`: Claude API key
- `WEBHOOK_SECRET`: (Optional) Secret for GitHub webhooks
- `LOG_LEVEL`: Logging level (DEBUG, INFO, WARNING, ERROR)

## Deployment Options

### Docker

```bash
docker-compose up -d
```

### GitHub Action

Add to `.github/workflows/pr-review.yml` in your repository:

```yaml
name: PR Review
on:
  pull_request:
    types: [opened, synchronize]

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: your-org/pr-reviewer@main
        with:
          anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
```

### Standalone Service

```bash
# Install as systemd service
sudo cp pr-reviewer.service /etc/systemd/system/
sudo systemctl enable pr-reviewer
sudo systemctl start pr-reviewer
```

## How It Works

1. **PR Detection**: Monitors configured repositories for new/updated PRs
2. **Code Analysis**: Fetches PR diff and analyzes with Claude AI
3. **Review Generation**: Creates detailed feedback with inline suggestions
4. **Comment Posting**: Posts review using GitHub's suggestion format

## Example Review

The bot posts reviews with:
- Overall feedback summary
- Line-specific comments with code suggestions
- One-click applicable fixes using GitHub's suggestion blocks

## Contributing

Contributions are welcome! Please read our contributing guidelines and submit PRs.

## License

MIT License - see LICENSE file for details