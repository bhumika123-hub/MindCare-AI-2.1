# MindCare AI 2.1

An educational mental-wellness prototype built with Streamlit and Python, aligned with SDG 3 – Good Health and Well-being.

## Features

- Daily mood and energy check-in.
- Optional journal reflection using a pretrained text emotion-classification model.
- General, non-clinical supportive suggestions.
- Guided breathing instructions.
- Mood trend chart and CSV export.
- Support resources, including India's Tele-MANAS service (14416).

## Safety and limitations

This is not a diagnostic, treatment, or crisis-care tool. Emotion labels are uncertain descriptions of text patterns, not diagnoses or severity scores. The phrase-based crisis alert is limited and may miss urgent situations; it is not a safety system. In India, call Tele-MANAS at 14416 for mental-health support. In immediate danger, call 112.

Do not enter identifying or sensitive information. Model output can be wrong or biased and is not a clinical assessment.

## Technology

- Python
- Streamlit
- Hugging Face Transformers
- PyTorch
- Pandas
- Plotly

Pretrained model: [j-hartmann/emotion-english-distilroberta-base](https://huggingface.co/j-hartmann/emotion-english-distilroberta-base)

## Run on Windows

```bash
python -m venv .venv
.venv\\Scripts\\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

The first run downloads the pretrained model and may take several minutes. Internet access is required for the initial model download.

## Local data and privacy

The app creates a local SQLite database named `mindcare.db` when it runs. It stores registered account information (password hashes and salts) and mood entries on the machine where the app runs. The database is intentionally excluded from this repository using `.gitignore`. Do not commit database files, real journal entries, passwords, API keys, or other personal information.

The app's local SQLite storage is not a production-grade hosted data service. Anyone deploying a public instance should review authentication, data protection, access controls, and privacy requirements before collecting user data.

## Suggested manual testing

Test account registration and sign-in, each mood option, fictional journal sentences, breathing instructions, mood history, chart rendering, CSV export, and the support page. Use fictional data during demonstrations.

## Project structure

```text
MindCare-AI-2.1/
├── app.py
├── requirements.txt
├── README.md
└── .gitignore
```
