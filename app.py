import html
import streamlit as st
from dotenv import load_dotenv
from utils.audio_processor import process_input
from core.transcriber import transcribe_all
from core.summarizer import summarize, generate_title
from core.extractor import extract_action_items, extract_key_decisions, extract_questions
from core.rag_engine import build_rag_chain, ask_question

load_dotenv()
st.set_page_config(page_title="Playback", page_icon="▶️", layout="wide",
                   initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Anybody:wdth,wght@50..150,800&family=Instrument+Sans:wght@400;500;700&display=swap');
:root{--blue:#2337d9;--deep:#14208c;--shade:#0b1150;--yellow:#ffd43b;--red:#ff5c3a;--white:#fff}
.stApp{background:var(--blue);color:var(--white)}
[data-testid="stHeader"]{background:transparent}
.stApp p,.stApp li,.stApp label,.stApp summary,[data-testid="stText"]{font-family:'Instrument Sans',sans-serif;color:var(--white)}
h1,h2,h3{font-family:'Anybody',sans-serif!important;color:var(--white)!important}
[data-testid="stSidebar"]{background:var(--deep)}
.stTextInput [data-baseweb],.stTextInput input,.stSelectbox [data-baseweb="select"]>div,[data-testid="stChatInput"] div,[data-testid="stChatInput"] textarea{background:#fff!important;color:var(--shade)!important}
.stSelectbox [data-baseweb="select"] *{color:var(--shade)!important}
.stButton>button{background:var(--yellow);border:2px solid var(--shade);border-radius:4px;box-shadow:5px 5px 0 var(--shade);transition:.15s}
.stButton>button p{color:var(--shade);font-weight:700}
.stButton>button:hover{transform:translate(-2px,-2px);box-shadow:8px 8px 0 var(--red)}
.stButton>button:active{transform:translate(4px,4px);box-shadow:0 0 0 var(--shade)}
.stButton>button:focus-visible{outline:3px solid #fff;outline-offset:3px}

.title{font:800 clamp(2.6rem,7vw,6rem)/.95 'Anybody',sans-serif;margin:.5rem 0 1.5rem}
.title span{display:inline-block;margin-right:.25em;animation:drop .8s cubic-bezier(.2,1.6,.4,1) backwards,stretch 5s ease-in-out 1s infinite alternate}
.wave{position:relative;display:flex;align-items:center;gap:4px;height:90px;overflow:hidden}
.wave i{flex:1;height:100%;background:var(--white);transform:scaleY(.1);animation:beat 1s ease-in-out infinite alternate}
.wave:after{content:"";position:absolute;top:0;bottom:0;width:4px;background:var(--red);animation:play 7s linear infinite}
.ticker{overflow:hidden;white-space:nowrap;background:var(--yellow);margin:1rem 0 2rem;transform:rotate(-1deg)}
.ticker div{display:inline-block;animation:scroll 22s linear infinite;font:800 1.1rem/2.6 'Anybody',sans-serif;color:var(--shade)}

.demo{display:grid;gap:.9rem;max-width:640px}
.demo div{background:#fff;color:var(--shade);padding:.9rem 1.2rem;box-shadow:7px 7px 0 var(--shade);animation:slide 8s ease-in-out infinite both}
.demo div:nth-child(2){animation-delay:.8s;margin-left:3rem}
.demo div:nth-child(3){animation-delay:1.8s;background:var(--yellow)}
.demo b{margin-right:.6rem;color:var(--blue)}

.step{display:flex;gap:.7rem;align-items:center;padding:.4rem 0;opacity:.55}
.dot{width:12px;height:12px;background:#fff}
.step.active{opacity:1}.step.active .dot{background:var(--yellow);animation:spin .8s linear infinite}
.step.done{opacity:1}.step.done .dot{background:var(--red)}

.st-key-summary,.st-key-insights,.st-key-chat{background:var(--deep);border:2px solid var(--shade);box-shadow:8px 8px 0 var(--shade);padding:1.4rem;animation:slide-in .7s cubic-bezier(.2,1.3,.4,1) backwards}
.st-key-insights{animation-delay:.2s}.st-key-chat{animation-delay:.4s}
[data-baseweb="tab-highlight"]{background:var(--yellow)}
[data-baseweb="tab-panel"],[data-testid="stChatMessage"]{animation:slide-in .4s ease-out}
[data-testid="stChatMessage"]{background:var(--blue)}

@keyframes drop{from{opacity:0;transform:translateY(-70px) rotate(-8deg)}}
@keyframes stretch{from{font-stretch:80%}to{font-stretch:120%}}
@keyframes beat{to{transform:scaleY(1)}}
@keyframes play{from{left:0}to{left:100%}}
@keyframes scroll{to{transform:translateX(-50%)}}
@keyframes slide{0%{opacity:0;transform:translateX(-60px)}10%,90%{opacity:1;transform:none}100%{opacity:0;transform:translateX(40px)}}
@keyframes slide-in{from{opacity:0;transform:translateY(40px)}}
@keyframes spin{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.wave i{transform:scaleY(.5)}}
</style>
""", unsafe_allow_html=True)

for key, default in {"result": None, "chat_history": [], "pipeline_steps": {}}.items():
    st.session_state.setdefault(key, default)

STEPS = {"audio": "Getting the audio", "transcript": "Writing it down", "title": "Naming it",
         "summary": "Boiling it down", "extract": "Picking out the to-dos", "rag": "Getting ready for questions"}


def draw_steps(slot):
    state = st.session_state.pipeline_steps
    slot.markdown("".join(
        f'<div class="step {state.get(k, "")}"><span class="dot"></span>{v}</div>'
        for k, v in STEPS.items()), unsafe_allow_html=True)


def wave():
    bars = "".join(
        f'<i style="animation-delay:-{(i * 7 % 13) / 9:.2f}s;animation-duration:{0.6 + (i * 5 % 11) / 10:.1f}s"></i>'
        for i in range(56))
    words = "Who said what &nbsp;/&nbsp; What got decided &nbsp;/&nbsp; Who owes what &nbsp;/&nbsp; What's still open &nbsp;/&nbsp; "
    return f'<div class="wave" aria-hidden="true">{bars}</div><div class="ticker"><div>{words * 6}</div></div>'


def headline(text):
    return '<div class="title">' + "".join(
        f'<span style="animation-delay:{i * .12:.2f}s,1s">{html.escape(w)}</span> '
        for i, w in enumerate(text.split())) + '</div>'


with st.sidebar:
    st.markdown("## Playback")
    source = st.text_input("Paste a YouTube link or file path", placeholder="https://youtube.com/watch?v=...")
    language = st.selectbox("What language is it in?", ["english", "hinglish"])
    run_btn = st.button("Go through it", use_container_width=True)
    steps_slot = st.empty()
    if st.session_state.pipeline_steps:
        draw_steps(steps_slot)

result = st.session_state.result
heading = str(result["title"]) if result and not run_btn else "Missed the meeting?"
st.markdown(headline(heading) + wave(), unsafe_allow_html=True)

if run_btn:
    if not source.strip():
        st.error("Paste a link or file path first.")
    else:
        st.session_state.update(result=None, chat_history=[], pipeline_steps={})

        def run(key, fn, *args):
            st.session_state.pipeline_steps[key] = "active"
            draw_steps(steps_slot)
            out = fn(*args)
            st.session_state.pipeline_steps[key] = "done"
            draw_steps(steps_slot)
            return out

        try:
            with st.spinner("Listening. Long videos take a while."):
                chunks = run("audio", process_input, source.strip())
                text = run("transcript", transcribe_all, chunks, language)
                title = run("title", generate_title, text)
                summary = run("summary", summarize, text)
                actions, decisions, questions = run("extract", lambda t: (
                    extract_action_items(t), extract_key_decisions(t), extract_questions(t)), text)
                chain = run("rag", build_rag_chain, text)
        except Exception as e:
            st.session_state.pipeline_steps = {
                k: v for k, v in st.session_state.pipeline_steps.items() if v == "done"}
            draw_steps(steps_slot)
            st.error(f"That didn’t work: {e}")
        else:
            st.session_state.result = dict(
                title=title, transcript=text, summary=summary, action_items=actions,
                key_decisions=decisions, open_questions=questions, rag_chain=chain)
            st.rerun()

elif result:
    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(key="summary"):
            st.subheader("The short version")
            st.markdown(result["summary"])
        with st.expander("Every word"):
            with st.container(height=300):
                st.text(result["transcript"])
    with right, st.container(key="insights"):
        tabs = st.tabs(["To do", "Decided", "Still open"])
        for tab, key in zip(tabs, ["action_items", "key_decisions", "open_questions"]):
            with tab:
                st.markdown(result[key])

    with st.container(key="chat"):
        st.subheader("Ask about it")
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        question = st.chat_input("Who is doing what?")
        if question:
            with st.spinner("Checking the transcript…"):
                answer = ask_question(result["rag_chain"], question)
            st.session_state.chat_history += [
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer}]
            st.rerun()
        if st.session_state.chat_history and st.button("Clear chat"):
            st.session_state.chat_history = []
            st.rerun()

else:
    st.markdown("""<p>Here’s an example of what you get back.</p><div class="demo">
<div><b>Priya</b>Can we move the launch to Friday?</div>
<div><b>Arjun</b>Fine by me. I’ll tell the client today.</div>
<div><b>To do</b>Arjun tells the client about Friday.</div></div>""", unsafe_allow_html=True)