# Lesson 2 Exact Commands Reference

## 1. Install uv & Isolated Python 3.12
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
which uv && uv --version
uv python install 3.12
```

## 2. Initialize agentic-lab & Verify Python
```bash
mkdir -p ~/agentic-lab && cd ~/agentic-lab
uv init --bare --name agentic-lab --python 3.12
uv add httpx pydantic
uv run python hello_agent_env.py
```

## 3. Install nvm, Node.js LTS, TypeScript & tsx
```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
source "$HOME/.nvm/nvm.sh"
nvm install --lts
node -v && npm -v
npm install -g typescript tsx
tsc --version && tsx --version
npx tsc --init --target ES2022 --module NodeNext --moduleResolution NodeNext --strict
tsx hello_mcp_env.ts
```

## 4. Git Secret Hygiene & Initial Commit
```bash
git --version
nl -ba .gitignore
git init -b main
git config user.name "Emmanuel Corels"
git config user.email "emmanuel@emmanuelcorels.com"
git add . && git status --short
git commit -m "chore: initialize clean polyglot agentic-lab"
git log --oneline
```

## 5. Docker CLI & Container Blueprint
```bash
sudo apt-get update && sudo apt-get install -y docker-cli
which docker && docker --version
cat Dockerfile
cat docker-compose.yml
```
