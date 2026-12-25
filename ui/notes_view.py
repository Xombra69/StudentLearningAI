import hashlib
import html
import json
from pathlib import Path

import markdown
import streamlit as st
import streamlit.components.v1 as components

from agents import notes_agent
from database import db
from rag import library

TYPES = (".pdf", ".docx", ".txt", ".md")

PAGE = """
<style>
  body {margin: 0; font-family: sans-serif; color: #E8EEF9;}
  #bar {position: sticky; top: 0; display: flex; gap: 8px; flex-wrap: wrap;
        padding: 8px; background: #1B2646; border-radius: 12px; z-index: 5;}
  #bar button {border: 1px solid #2A3A66; border-radius: 10px; padding: 6px 12px;
        cursor: pointer; font-size: 14px; background: #161F38; color: #E8EEF9;}
  #bar button:hover {border-color: #4C8DFF;}
  #notes {padding: 4px 14px 14px; line-height: 1.65; font-size: 16px;}
  #notes h2 {color: #8FB8FF;}
  #notes code {background: #0B1020; padding: 1px 5px; border-radius: 5px;}
  .h1 {background: #FFE066; color: #1A1A1A;}
  .h2 {background: #7EE2A8; color: #111;}
  .h3 {background: #FF9ECF; color: #111;}
  .u {text-decoration: underline; text-decoration-thickness: 2px;
      text-underline-offset: 3px; text-decoration-color: #4C8DFF;}
</style>
<div id="bar">
  <button data-t="h" data-v="1" style="background:#FFE066;color:#111">Yellow</button>
  <button data-t="h" data-v="2" style="background:#7EE2A8;color:#111">Green</button>
  <button data-t="h" data-v="3" style="background:#FF9ECF;color:#111">Pink</button>
  <button data-t="u" data-v="1"><u>Underline</u></button>
  <button data-t="x" data-v="0">Clear</button>
  <span style="font-size:13px;opacity:.7;align-self:center">Select text, then click a tool</span>
</div>
<div id="notes">__BODY__</div>
<script>
const KEY = "notes-marks:" + __KEY__;
const root = document.getElementById("notes");
const original = root.innerHTML;
let ops = [];
try { ops = JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) {}

function render() {
  root.innerHTML = original;
  const length = root.textContent.length;
  const h = new Uint8Array(length), u = new Uint8Array(length);
  for (const o of ops) (o.t === "h" ? h : u).fill(o.v, o.s, o.e);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  let pos = 0;
  for (const node of nodes) {
    const text = node.nodeValue, start = pos;
    pos += text.length;
    if (!h.subarray(start, pos).some(Boolean) && !u.subarray(start, pos).some(Boolean)) continue;
    const frag = document.createDocumentFragment();
    let i = 0;
    while (i < text.length) {
      let j = i + 1;
      while (j < text.length && h[start + j] === h[start + i] && u[start + j] === u[start + i]) j++;
      const piece = text.slice(i, j);
      if (h[start + i] || u[start + i]) {
        const span = document.createElement("span");
        span.className = (h[start + i] ? "h" + h[start + i] : "") + (u[start + i] ? " u" : "");
        span.textContent = piece;
        frag.appendChild(span);
      } else {
        frag.appendChild(document.createTextNode(piece));
      }
      i = j;
    }
    node.replaceWith(frag);
  }
}

function offsetOf(node, offset) {
  const r = document.createRange();
  r.selectNodeContents(root);
  r.setEnd(node, offset);
  return r.toString().length;
}

function apply(t, v) {
  const sel = window.getSelection();
  if (!sel.rangeCount || sel.isCollapsed) return;
  const r = sel.getRangeAt(0);
  if (!root.contains(r.commonAncestorContainer)) return;
  const s = offsetOf(r.startContainer, r.startOffset);
  const e = offsetOf(r.endContainer, r.endOffset);
  if (e <= s) return;
  if (t === "x") { ops.push({t: "h", s, e, v: 0}); ops.push({t: "u", s, e, v: 0}); }
  else ops.push({t, s, e, v});
  try { localStorage.setItem(KEY, JSON.stringify(ops)); } catch (err) {}
  sel.removeAllRanges();
  render();
}

const bar = document.getElementById("bar");
bar.addEventListener("mousedown", (e) => e.preventDefault());
bar.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (b) apply(b.dataset.t, Number(b.dataset.v));
});
render();
</script>
"""


def annotated(content, key, height=520):
    """Show notes with highlight and underline tools. Notes are never changed."""
    safe = html.escape(content, quote=False)
    body = markdown.markdown(safe, extensions=["extra", "sane_lists"])
    page = PAGE.replace("__BODY__", body).replace("__KEY__", json.dumps(key))
    components.html(page, height=height, scrolling=True)


def note_key(student_id, content):
    return f"{student_id}-{hashlib.md5(content.encode('utf-8')).hexdigest()[:12]}"


def file_name(title):
    safe = "".join(c for c in title if c.isalnum() or c in " -_").strip()
    return (safe or "notes") + ".md"


def show():
    st.header(":material/edit_note: Study Notes")
    st.caption("Turn your study material into clear notes. Select text to highlight "
               "or underline it.")
    student_id = st.session_state.get("student_id")
    subjects = {s["id"]: s["name"] for s in db.list_subjects(student_id)}
    if st.session_state.get("notes_subject") not in subjects:
        st.session_state.pop("notes_subject", None)      # all subjects
    subject_id = st.session_state.get("notes_subject")
    all_files = [f["name"] for f in library.list_files(student_id)]
    files = sorted({f["name"] for f in library.list_files(student_id, subject_id)})

    # Arriving from the Progress page: fill in the topic and start writing
    prefill = st.session_state.pop("notes_prefill", None)
    subject_prefill = st.session_state.pop("notes_prefill_subject", None)
    auto = bool(prefill and all_files)
    if auto:
        st.session_state["notes_topic"] = prefill
        subject_id = subject_prefill if subject_prefill in subjects else None
        files = sorted({f["name"] for f in library.list_files(student_id, subject_id)})
        if not files:
            subject_id, files = None, sorted(set(all_files))
        st.session_state["notes_subject"] = subject_id
        st.session_state["notes_files"] = files
    elif "notes_files" in st.session_state:
        st.session_state["notes_files"] = [
            f for f in st.session_state["notes_files"] if f in files]

    if not all_files:
        st.info("Add study material on the Library page first.")
        st.page_link(st.session_state.nav_pages["Library"], label="Go to Library",
                     icon=":material/arrow_forward:")
    else:
        st.selectbox("Subject", [None, *subjects], key="notes_subject",
                     format_func=lambda i: "All subjects" if i is None else subjects[i])
        chosen = st.multiselect("Choose material", files, key="notes_files")
        topic = st.text_input("Focus on one topic (optional)",
                              placeholder="Leave empty to cover everything",
                              key="notes_topic")
        if st.button("✨ Generate notes", type="primary") or auto:
            if not chosen:
                st.error("Choose at least one file.")
            else:
                bar = st.progress(0.0, text="Starting...")

                def progress(number, total):
                    bar.progress((number - 1) / total,
                                 text=f"Writing part {number} of {total}...")

                try:
                    content, truncated = notes_agent.generate_notes(
                        student_id, chosen, topic, progress, subject_id)
                except Exception as error:
                    bar.empty()
                    st.error(f"Could not write the notes. Try again. ({error})")
                else:
                    bar.empty()
                    if not content:
                        st.warning("No text was found for that selection.")
                    else:
                        title = topic.strip() or ", ".join(Path(c).stem for c in chosen)
                        st.session_state.draft_notes = {
                            "student": student_id, "title": title[:80],
                            "content": content, "truncated": truncated}

    draft = st.session_state.get("draft_notes")
    if draft and draft["student"] == student_id:
        st.subheader(draft["title"])
        if draft["truncated"]:
            st.warning("The material was long, so only the first part is covered. "
                       "Use the topic box to focus on the rest.")
        annotated(draft["content"], note_key(student_id, draft["content"]))
        left, right = st.columns(2)
        if left.button("💾 Save notes"):
            db.save_note(student_id, draft["title"], draft["content"])
            del st.session_state["draft_notes"]
            st.rerun()
        right.download_button("⬇️ Download", draft["content"],
                              file_name=file_name(draft["title"]), mime="text/markdown")

    saved = db.get_notes(student_id)
    if saved:
        st.subheader("Saved notes")
        for note in saved:
            with st.expander(f"{note['title']} ({note['created_at'][:10]})"):
                annotated(note["content"], note_key(student_id, note["content"]))
                a, b = st.columns(2)
                a.download_button("⬇️ Download", note["content"],
                                  file_name=file_name(note["title"]),
                                  mime="text/markdown", key=f"dl{note['id']}")
                if b.button("🗑️ Delete", key=f"del{note['id']}"):
                    db.delete_note(note["id"])
                    st.rerun()
