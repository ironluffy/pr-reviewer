#!/bin/bash

echo "🚀 Setting up PR Reviewer for ironluffy/rancher-k8s-setup"

# Check if Python 3.11+ is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.11+"
    exit 1
fi

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install dependencies
echo "📚 Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create logs directory
mkdir -p logs

# Check for environment variables
if [ ! -f .env ]; then
    echo "❌ .env file not found. Please create it from .env.example"
    exit 1
fi

# Check if tokens are set
if grep -q "your_github_personal_access_token_here" .env; then
    echo "⚠️  Please update GITHUB_TOKEN in .env file"
    echo "   Create a token at: https://github.com/settings/tokens"
    echo "   Required scopes: repo, write:discussion"
fi

if grep -q "your_anthropic_api_key_here" .env; then
    echo "⚠️  Please update ANTHROPIC_API_KEY in .env file"
    echo "   Get your key at: https://console.anthropic.com/settings/keys"
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "To run the PR reviewer:"
echo "  1. Make sure you've updated the tokens in .env"
echo "  2. Activate virtual environment: source venv/bin/activate"
echo "  3. Run: python -m src.main"
echo ""
echo "The bot will monitor: https://github.com/ironluffy/rancher-k8s-setup"