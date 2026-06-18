# Contributing

Thank you for your interest in contributing to PDF Tools App!

## Getting Started

1. Fork the repository and clone your fork.
2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate      # macOS/Linux
   venv\Scripts\activate         # Windows
   pip install -r requirements.txt
   ```
3. Run the app locally to make sure everything works:
   ```bash
   streamlit run app.py
   ```

## How to Contribute

### Reporting Bugs

Open an issue with:
- A clear title and description
- Steps to reproduce the problem
- Expected vs. actual behavior
- Python version, OS, and relevant dependency versions

### Suggesting Features

Open an issue with:
- A description of the feature and the problem it solves
- Any relevant examples or prior art

### Submitting a Pull Request

1. Create a branch from `main` with a descriptive name (e.g., `feat/add-pdf-split-range`, `fix/compress-corrupted-output`).
2. Make your changes. Each tool lives in its own file under `tools/`; keep new tools there and wire them up in `app.py`.
3. Test your changes manually in the Streamlit UI — exercise the happy path and edge cases.
4. Open a pull request against `main` with a clear description of what changed and why.

## Code Style

- Follow [PEP 8](https://peps.python.org/pep-0008/).
- Keep tool functions focused and side-effect-free where possible (accept inputs, return output bytes/paths).
- No comments that describe *what* the code does — use clear names. Add a comment only when the *why* is non-obvious.

## Adding a New Tool

1. Create `tools/your_tool.py` with a single well-named function.
2. Export it from `tools/__init__.py`.
3. Add it to the appropriate sidebar category in `app.py`.
4. Update the features table in `README.md`.

## License

By contributing you agree that your contributions will be licensed under the [MIT License](LICENSE).
