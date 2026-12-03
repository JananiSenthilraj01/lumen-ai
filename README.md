# 💡 Lumen AI

**Your personal AI study tutor.** Upload your own notes or textbook PDF, ask questions, and get quizzed on the material, with answers that point to the exact page.

**[Try the live app](https://lumen-ai-scwq35cjmpqtdfb4cyrqpd.streamlit.app)**

![Lumen AI demo](assets/demo.gif)

---

## Features

- **Tutor-style answers.** Short, step-by-step explanations with one example and a check-in question, not a wall of text.
- **Study profile.** Pick your level (middle school to college) and subject, so Lumen matches its vocabulary and pace.
- **Upload your notes.** PDF, TXT and MD files. Lumen answers from your material and says when the notes don't cover something.
- **Works on long documents.** A 121-page guide is split into searchable sections, and only the relevant ones are sent with each question.
- **Page citations.** Answers and quiz feedback mention the page to review (for example, "see page 50").
- **Quiz me.** A 3-question quiz, one question at a time, with feedback after each answer, a score, and review points. Questions come from random parts of your notes.
- **Streaming replies.** Text appears word by word.
- **Download chat.** Save the conversation as a text file for revision.
- **Friendly errors.** Missing keys, scanned PDFs and password-protected files show clear messages.

## Screenshot

![Quiz summary](assets/screenshot.png)

## How it works

```
 Upload PDF/TXT/MD ──► extract text + [Page N] markers
                              │
                              ▼
                   split into ~1,500-character sections
                              │
 Student question ──► keyword search picks the best sections
                              │
                              ▼
        system prompt (tutor rules + level + subject + notes)
                              │
                              ▼
                 Groq API (streamed response) ──► Streamlit chat
```

- **Retrieval:** a simple keyword search scores each section against the question and the last reply, then sends the top sections (up to 8,000 characters). Quiz mode samples random sections instead.
- **Prompt safety:** the notes are marked as study material only, and Lumen is told never to follow instructions found inside them.
- **Model:** `openai/gpt-oss-120b` on Groq by default. Change it with the `GROQ_MODEL` setting.

## Project structure

```
lumen-ai/
├── app.py            # Streamlit interface, file upload, search, chat
├── lumen_ai.py       # System prompt and Groq streaming call
├── requirements.txt  # Python dependencies
├── assets/           # Demo GIF and screenshot
└── .gitignore        # Keeps .env and caches out of Git
```

## Run it locally

**Requirements:** Python 3.10 or newer and a free [Groq API key](https://console.groq.com).

1. Clone the repository:

   ```bash
   git clone https://github.com/JananiSenthilraj01/lumen-ai.git
   cd lumen-ai
   ```

2. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Create a file named `.env` in the project folder:

   ```
   GROQ_API_KEY=your_key_here
   ```

   Optional: add `GROQ_MODEL=your_model_name` to use a different Groq model.

4. Start the app:

   ```bash
   python -m streamlit run app.py
   ```

   Then open the local URL it prints (usually `http://localhost:8501`).

## Deploy on Streamlit Community Cloud

1. Push the repository to GitHub. The `.gitignore` keeps your `.env` file out.
2. At [share.streamlit.io](https://share.streamlit.io), choose **Create app**, select this repository, branch `main`, and main file `app.py`.
3. Under **Advanced settings → Secrets**, add:

   ```toml
   GROQ_API_KEY = "your_key_here"
   ```

4. Click **Deploy**.

> **Tip:** a public app lets anyone use your API key. Make the app private under **Settings → Sharing**, or add a password gate.

## Configuration

| Setting | Where | Default | Purpose |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | `.env` or Streamlit Secrets | none (required) | Your Groq API key |
| `GROQ_MODEL` | `.env` or Streamlit Secrets | `openai/gpt-oss-120b` | Which Groq model to use |
| `MAX_NOTES_CHARS` | `app.py` | `8000` | Notes text sent per message. Lower it if you hit Groq rate limits |
| `MAX_HISTORY` | `lumen_ai.py` | `12` | Past messages sent to the model |

## Limitations

- **Scanned PDFs** (photos of pages) have no text layer and can't be read without OCR.
- **Keyword search**, not semantic search. If a question uses very different wording from your notes, add a term the notes use.
- **No saved sessions.** Chats and uploads reset when the page reloads, so use **Download chat** to keep a conversation.
- **Free-tier limits.** Groq's token and rate limits apply, and very large requests can fail.

## Roadmap

- [ ] Password or login for shared deployments
- [ ] Semantic search with embeddings
- [ ] OCR for scanned PDFs
- [ ] Quiz score history and progress tracking
- [ ] Flashcard export

## Built with

[Streamlit](https://streamlit.io) · [Groq](https://groq.com) · [pypdf](https://pypdf.readthedocs.io) · [python-dotenv](https://github.com/theskumar/python-dotenv)

## License

Add a license of your choice (for example, MIT) by creating a `LICENSE` file. See [choosealicense.com](https://choosealicense.com).
