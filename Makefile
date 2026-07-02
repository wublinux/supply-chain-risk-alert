.PHONY: install init-data dashboard api test lint clean docker-up docker-down

# Install dependencies
install:
	pip install -e ".[dev]"

# Initialize sample data
init-data:
	python scripts/init_data.py

# Run Streamlit dashboard
dashboard:
	streamlit run src/dashboard/app.py --server.port 8501

# Run FastAPI server
api:
	uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

# Run tests
test:
	pytest tests/ -v --cov=src --cov-report=html

# Run linting
lint:
	ruff check src/ tests/
	mypy src/

# Clean generated files
clean:
	rm -rf data/processed/*
	rm -rf .pytest_cache htmlcov .mypy_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

# Docker commands
docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

# Run all checks
check: lint test

# Format code
format:
	ruff format src/ tests/
	ruff check --fix src/ tests/

# Help
help:
	@echo "Available commands:"
	@echo "  make install      - Install dependencies"
	@echo "  make init-data    - Initialize sample data"
	@echo "  make dashboard    - Run Streamlit dashboard"
	@echo "  make api          - Run FastAPI server"
	@echo "  make test         - Run tests"
	@echo "  make lint         - Run linting"
	@echo "  make clean        - Clean generated files"
	@echo "  make docker-up    - Start Docker containers"
	@echo "  make docker-down  - Stop Docker containers"
	@echo "  make check        - Run lint + test"
	@echo "  make format       - Format code"
