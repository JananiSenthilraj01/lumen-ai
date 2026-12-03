import io
import logging
import os
import random
import re

import streamlit as st
from dotenv import load_dotenv
from pypdf import PdfReader

from lumen_ai import generate_reply_stream

# Load environment variables
load_dotenv()
logging.basicConfig(level=logging.INFO)

LEVELS = [
    "Not specified",
    "Middle school (Grades 6-8)",
    "High school (Grades 9-12)",
    "College / University",
    "Self-learner / Adult",
]

SUBJECTS = [
    "Any subject",
    "Mathematics",
    "Physics",
    "Chemistry",
    "Biology",
    "Programming",
    "History",
    "English / Languages",
    "Economics",
]

# Most notes text sent to the model per message (about 2,000 tokens).
# Raise it (e.g. 10000-12000) if your Groq plan allows more.
MAX_NOTES_CHARS = 8000
CHUNK_SIZE = 1500

QUIZ_REQUEST = "Quiz me on what we just covered."
QUIZ_NOTES_REQUEST = "Quiz me on my uploaded notes."

PAGE_RE = re.compile(r"\[Page (\d+)\]")

STOPWORDS = {
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "that", "this", "these", "those", "with", "from", "into", "about",
    "does", "have", "has", "had", "are", "was", "were", "been", "being",
    "the", "and", "for", "you", "your", "can", "could", "would", "should",
    "explain", "tell", "give", "show", "please", "mean", "means", "like",
    "then", "than", "them", "they", "their", "there", "here", "some",
}


@st.cache_data(show_spinner=False)
def read_file(name: str, data: bytes):
    """Return (text, error) for an uploaded PDF or text file."""
    try:
        if name.lower().endswith(".pdf"):
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                return "", "is password-protected and can't be read."

            page_texts = [
                (page.extract_text() or "").strip() for page in reader.pages
            ]
            if not any(page_texts):
                return "", "has no readable text (it may be a scanned image)."

            # Mark every page so Lumen can cite page numbers
            text = "\n\n".join(
                f"[Page {number}]\n{content}"
                for number, content in enumerate(page_texts, start=1)
                if content
            )
            return text, None

        return data.decode("utf-8", errors="ignore").strip(), None

    except Exception:
        logging.exception("Could not read %s", name)
        return "", "could not be read."


def _last_page(text, current):
    """Return the last [Page N] number found in `text`, else `current`."""
    found = PAGE_RE.findall(text)
    return int(found[-1]) if found else current


@st.cache_data(show_spinner=False)
def split_chunks(text: str, size: int = CHUNK_SIZE):
    """Split notes into chunks of roughly `size` characters.

    Every chunk starts with a page marker, so Lumen can always cite a page.
    """
    pieces = []  # (text, page that was active when the piece began)
    page = None

    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        # PDFs often have few blank lines, so cut long blocks ourselves
        while len(para) > size:
            cut = para.rfind("\n", 0, size)
            if cut < size // 2:
                cut = para.rfind(" ", 0, size)
            if cut <= 0:
                cut = size
            piece = para[:cut].strip()
            pieces.append((piece, page))
            page = _last_page(piece, page)
            para = para[cut:].strip()
        if para:
            pieces.append((para, page))
            page = _last_page(para, page)

    def finish(block, start_page):
        block = block.strip()
        if start_page and not block.startswith("[Page"):
            block = f"[Page {start_page}, continued]\n{block}"
        return block

    chunks, current, start_page = [], "", None
    for piece, piece_page in pieces:
        if current and len(current) + len(piece) + 2 > size:
            chunks.append(finish(current, start_page))
            current = ""
        if not current:
            start_page = piece_page
        current += piece + "\n\n"
    if current.strip():
        chunks.append(finish(current, start_page))

    return chunks


def pick_relevant(chunks, query, limit=MAX_NOTES_CHARS, quiz=False):
    """Choose the chunks that best match `query`, up to `limit` characters."""
    if not chunks:
        return ""

    if quiz:
        # Random sections, so each quiz covers different parts of the notes
        order = random.sample(range(len(chunks)), len(chunks))
    else:
        words = {
            w
            for w in re.findall(r"[a-z0-9_]{3,}", query.lower())
            if w not in STOPWORDS
        }
        lowered = [chunk.lower() for chunk in chunks]
        scores = [sum(chunk.count(w) for w in words) for chunk in lowered]
        # Ties (including all-zero) keep document order
        order = sorted(range(len(chunks)), key=lambda i: -scores[i])

    chosen, total = [], 0
    for i in order:
        if total + len(chunks[i]) > limit:
            continue
        chosen.append(i)
        total += len(chunks[i])

    # Present the chosen sections in their original order
    return "\n\n...\n\n".join(chunks[i] for i in sorted(chosen))


def last_assistant_text(messages):
    for message in reversed(messages):
        if message["role"] == "assistant":
            return message["content"]
    return ""


def chat_as_text(messages):
    """Format the conversation for the download button."""
    lines = []
    for message in messages:
        speaker = "You" if message["role"] == "user" else "Lumen"
        lines.append(f"{speaker}:\n{message['content']}\n")
    return "\n".join(lines)


# Page configuration
st.set_page_config(
    page_title="Lumen AI",
    page_icon="💡",
    layout="centered",
)

# Application title
st.title("💡 Lumen AI")
st.caption("Your personal AI study tutor")

# Stop early with a clear message if the API key is missing
if not os.getenv("GROQ_API_KEY"):
    st.error("GROQ_API_KEY is missing. Add it to your .env file and restart the app.")
    st.stop()

# Initialize conversation history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Sidebar: student profile, notes and chat controls
with st.sidebar:
    st.header("Your study profile")
    level = st.selectbox("Level", LEVELS)
    subject = st.selectbox("Subject", SUBJECTS)

    st.divider()
    st.subheader("Your notes")
    uploads = st.file_uploader(
        "Upload PDF, TXT or MD files",
        type=["pdf", "txt", "md"],
        accept_multiple_files=True,
        help="Lumen will explain and quiz you from these files.",
    )

    notes_parts = []
    for upload in uploads or []:
        text, error = read_file(upload.name, upload.getvalue())
        if error:
            st.warning(f"{upload.name} {error}")
        elif text:
            notes_parts.append(f"--- File: {upload.name} ---\n{text}")

    all_notes = "\n\n".join(notes_parts)
    note_chunks = split_chunks(all_notes) if all_notes else []

    if note_chunks:
        st.caption(
            f"Lumen is using {len(notes_parts)} file(s) "
            f"({len(note_chunks)} sections). It searches them for each question."
        )

    st.divider()

    if st.button(
        "Quiz me",
        use_container_width=True,
        disabled=not (st.session_state.messages or all_notes),
        help="Get 3 practice questions",
    ):
        st.session_state.pending_prompt = (
            QUIZ_NOTES_REQUEST if all_notes else QUIZ_REQUEST
        )

    if st.session_state.messages:
        st.download_button(
            "Download chat",
            data=chat_as_text(st.session_state.messages),
            file_name="lumen_chat.txt",
            mime="text/plain",
            use_container_width=True,
        )

    if st.button("New chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pop("pending_prompt", None)
        st.rerun()

# Display previous messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Get student input (typed, or from the Quiz me button)
typed_prompt = st.chat_input("Ask Lumen anything...")
prompt = st.session_state.pop("pending_prompt", None) or typed_prompt

if prompt:
    # Display student question
    st.chat_message("user").markdown(prompt)

    # Snapshot history BEFORE adding the new prompt
    history = list(st.session_state.messages)

    # Pick which parts of the notes to send with this message
    notes_for_prompt = None
    if note_chunks:
        if len(all_notes) <= MAX_NOTES_CHARS:
            notes_for_prompt = all_notes
        else:
            is_quiz = prompt in (QUIZ_NOTES_REQUEST, QUIZ_REQUEST) or (
                prompt.lower().startswith("quiz me")
            )
            # Include Lumen's last message so short answers like "A" or
            # "yes" still find the section the conversation is about
            query = prompt + " " + last_assistant_text(history)
            notes_for_prompt = pick_relevant(
                note_chunks, query, limit=MAX_NOTES_CHARS, quiz=is_quiz
            )

    # Save student question
    st.session_state.messages.append({"role": "user", "content": prompt})

    # Generate AI response, streamed word by word
    with st.chat_message("assistant"):
        thinking = st.empty()
        thinking.caption("Lumen is thinking...")

        def token_stream():
            first = True
            for token in generate_reply_stream(
                prompt,
                history,
                level=level,
                subject=subject,
                notes=notes_for_prompt,
            ):
                if first:
                    thinking.empty()  # remove the note on the first token
                    first = False
                yield token

        try:
            reply = st.write_stream(token_stream())
            st.session_state.messages.append(
                {"role": "assistant", "content": reply}
            )
        except Exception:
            logging.exception("generate_reply_stream failed")
            thinking.empty()
            # Remove the unanswered prompt so history stays valid
            st.session_state.messages.pop()
            st.error("Lumen hit a problem. Please try again in a moment.")