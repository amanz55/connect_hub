.PHONY: bootstrap bootstrap-skipgen migrate upgrade downgrade current history heads clean

bootstrap:
	@chmod +x bootstrap.sh && ./bootstrap.sh

bootstrap-skipgen:
	@chmod +x bootstrap.sh && ./bootstrap.sh --skip-gen

migrate:
	@read -p "Enter a migration message: " msg; \
	alembic revision --autogenerate -m "$$msg"

upgrade:
	alembic upgrade head

downgrade:
	@read -p "Enter revision (e.g. -1 or <rev>): " rev; \
	alembic downgrade $$rev

current:
	alembic current

history:
	alembic history --verbose

heads:
	alembic heads

clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -r {} +
