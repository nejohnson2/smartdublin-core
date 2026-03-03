.PHONY: setup run dev clean

setup:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	mkdir -p uploads
	@echo ""
	@echo "Setup complete. Copy .env.example to .env and configure your LLM provider:"
	@echo "  cp .env.example .env"
	@echo ""

run:
	.venv/bin/python app.py

dev:
	FLASK_DEBUG=1 .venv/bin/flask run --port 5000

clean:
	rm -rf instance/ uploads/ __pycache__/
