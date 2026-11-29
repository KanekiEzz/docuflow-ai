.PHONY: install test test-ingestion lint format check run clean

# Install project and development dependencies
install:
	uv sync --all-groups $(install_data)


# Download external evaluation dataset
install-data:
	hf download DevLCodes/three-way-matching-dataset \
		--repo-type dataset \
		--local-dir data/three_way_matching

# Install everything
setup: install install-data

# Run all tests
test:
	uv run pytest -v

# Run ingestion tests only
test-ingestion:
	uv run pytest tests/ingestion/ -v

# Run model tests only
test-models:
	uv run pytest tests/models/ -v

#Run validation tests only
test-validation:
	uv run pytest tests/validation/ -v

# Run code quality checks
lint:
	uv run ruff check .

# Format Python files
format:
	uv run ruff format .

# Run lint and tests
check: lint test

# Run the application
run:
	uv run python -m docuflow.main

# Remove generated cache files
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache
