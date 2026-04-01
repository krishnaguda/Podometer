"""
╔══════════════════════════════════════════════════════╗
║  Podometer — Pomodoro Timer + Task Tracker          ║
║  Streamlit · No external APIs · Single file         ║
╚══════════════════════════════════════════════════════╝
"""

import streamlit as st
import time
import pandas as pd
from datetime import datetime

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Podometer",
    page_icon="🍅",
    layout="centered",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
def inject_css():
    st.markdown("""
    <style>
    /* Base */
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(160deg, #1a0a0a 0%, #1f1025 50%, #0d1117 100%);
        min-height: 100vh;
    }
    [data-testid="stHeader"] { background: transparent !important; }

    /* Timer display */
    .timer-display {
        font-size: 5rem;
        font-weight: 900;
        text-align: center;
        letter-spacing: .05em;
        line-height: 1.1;
        margin: .5rem 0;
        font-family: 'Courier New', monospace;
    }
    .timer-work  { color: #f97316; text-shadow: 0 0 30px rgba(249,115,22,.5); }
    .timer-break { color: #22d3ee; text-shadow: 0 0 30px rgba(34,211,238,.5); }

    /* Mode badge */
    .mode-badge-work {
        display:inline-block; background:rgba(249,115,22,.15);
        border:1px solid rgba(249,115,22,.4); color:#fb923c;
        padding:.2rem .9rem; border-radius:20px; font-weight:700;
        font-size:.85rem; margin-bottom:.5rem;
    }
    .mode-badge-break {
        display:inline-block; background:rgba(34,211,238,.15);
        border:1px solid rgba(34,211,238,.4); color:#22d3ee;
        padding:.2rem .9rem; border-radius:20px; font-weight:700;
        font-size:.85rem; margin-bottom:.5rem;
    }

    /* Section cards */
    .section-card {
        background: rgba(255,255,255,.04);
        border: 1px solid rgba(255,255,255,.08);
        border-radius: 14px;
        padding: 1.2rem 1.4rem;
        margin: .8rem 0;
    }

    /* Task chips */
    .task-active {
        background: rgba(249,115,22,.1);
        border: 1px solid rgba(249,115,22,.3);
        border-radius: 10px;
        padding: .6rem 1rem;
        color: #fed7aa;
        font-weight: 600;
        font-size: .95rem;
        margin: .4rem 0;
    }
    .task-done {
        background: rgba(34,197,94,.08);
        border: 1px solid rgba(34,197,94,.25);
        border-radius: 10px;
        padding: .5rem 1rem;
        color: #86efac;
        font-size: .88rem;
        margin: .25rem 0;
        text-decoration: line-through;
        opacity: .7;
    }

    /* Pomodoro dots */
    .pom-dots { font-size: 1.4rem; text-align:center; letter-spacing:.3rem; margin:.3rem 0; }

    /* Buttons */
    .stButton > button {
        border-radius: 9px !important;
        font-weight: 700 !important;
        transition: transform .15s, box-shadow .15s !important;
    }
    .stButton > button:hover { transform: translateY(-2px) !important; }

    /* Page title */
    .page-title {
        font-size: 2.2rem; font-weight: 900;
        background: linear-gradient(120deg,#f97316,#fb923c,#fbbf24);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        text-align: center; margin-bottom: .1rem;
    }
    .page-sub { text-align:center; color:#6b7280; font-size:.95rem; margin-bottom:.3rem; }

    /* Glow divider */
    .glowline {
        height:1px;
        background:linear-gradient(90deg,transparent,rgba(249,115,22,.45),transparent);
        margin:.9rem 0;
    }

    /* Dataframe */
    [data-testid="stDataFrame"] { border-radius:10px; overflow:hidden; }

    /* Expander */
    [data-testid="stExpander"] summary {
        color: #9ca3af !important; font-weight:600 !important;
    }

    /* Hide branding */
    #MainMenu, footer { visibility: hidden; }
    </style>
    """, unsafe_allow_html=True)


# ── Session state ─────────────────────────────────────────────────────────────
def init_state():
    defaults = {
        # Timer
        "running":          False,
        "timer_start":      None,   # time.time() when last started/resumed
        "remaining":        25 * 60, # seconds left
        "mode":             "work",  # "work" | "break"
        # Customisation
        "work_mins":        25,
        "break_mins":       5,
        # Tasks
        "current_task":     "",
        "task_input":       "",
        "completed_tasks":  [],
        # History
        "history":          [],
        "pomodoros_done":   0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ── Timer helpers ─────────────────────────────────────────────────────────────
def get_remaining() -> int:
    """Return live seconds remaining (accounts for elapsed since last start)."""
    if st.session_state.running and st.session_state.timer_start:
        elapsed = time.time() - st.session_state.timer_start
        return max(0, int(st.session_state.remaining - elapsed))
    return int(st.session_state.remaining)


def fmt_time(seconds: int) -> str:
    m, s = divmod(max(0, seconds), 60)
    return f"{m:02d}:{s:02d}"


def start_timer():
    st.session_state.timer_start = time.time()
    st.session_state.running = True


def pause_timer():
    if st.session_state.running:
        st.session_state.remaining = get_remaining()
        st.session_state.running = False
        st.session_state.timer_start = None


def reset_timer():
    st.session_state.running = False
    st.session_state.timer_start = None
    secs = (st.session_state.work_mins if st.session_state.mode == "work"
            else st.session_state.break_mins) * 60
    st.session_state.remaining = secs


def complete_session():
    """Called when countdown hits zero — log history and flip mode."""
    task = st.session_state.current_task or "—"
    mode = st.session_state.mode

    if mode == "work":
        duration = st.session_state.work_mins
        st.session_state.pomodoros_done += 1
        st.session_state.history.append({
            "🍅 Task":        task,
            "⏱ Duration":    f"{duration} min",
            "📋 Mode":        "Work",
            "🕐 Completed":   datetime.now().strftime("%H:%M:%S"),
            "📅 Date":        datetime.now().strftime("%b %d, %Y"),
        })
        # Auto-switch to break
        st.session_state.mode = "break"
        st.session_state.remaining = st.session_state.break_mins * 60
    else:
        # Break done — switch back to work
        st.session_state.mode = "work"
        st.session_state.remaining = st.session_state.work_mins * 60

    st.session_state.running = False
    st.session_state.timer_start = None


# ── Main App ──────────────────────────────────────────────────────────────────
def main():
    inject_css()
    init_state()

    # ── Title ─────────────────────────────────────────────────────────────────
    st.markdown('<div class="page-title">🍅 Podometer</div>', unsafe_allow_html=True)
    st.markdown('<div class="page-sub">Pomodoro Timer · Task Tracker · Session History</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="glowline"></div>', unsafe_allow_html=True)

    # ──────────────────────────────────────────────────────────────────────────
    # SECTION 1 — TIMER
    # ──────────────────────────────────────────────────────────────────────────
    remaining = get_remaining()

    # Check if timer just expired
    if st.session_state.running and remaining == 0:
        complete_session()
        mode_done = "✅ Work session complete! Starting break." if st.session_state.mode == "break" \
                    else "☕ Break over! Ready for next Pomodoro."
        st.success(mode_done)
        st.rerun()

    mode        = st.session_state.mode
    mode_label  = "🧠 Work Session" if mode == "work" else "☕ Break Time"
    badge_class = "mode-badge-work" if mode == "work" else "mode-badge-break"
    timer_class = "timer-work"      if mode == "work" else "timer-break"
    total_secs  = (st.session_state.work_mins if mode == "work"
                   else st.session_state.break_mins) * 60
    progress    = 1.0 - (remaining / total_secs) if total_secs > 0 else 0.0

    # Mode badge
    st.markdown(
        f'<div style="text-align:center">'
        f'<span class="{badge_class}">{mode_label}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Countdown display
    st.markdown(
        f'<div class="timer-display {timer_class}">{fmt_time(remaining)}</div>',
        unsafe_allow_html=True,
    )

    # Progress bar
    progress_color = "#f97316" if mode == "work" else "#22d3ee"
    st.markdown(
        f"""<div style="background:rgba(255,255,255,.08);border-radius:8px;
                        height:10px;margin:.4rem 0 .8rem;">
              <div style="background:{progress_color};width:{progress*100:.1f}%;
                          height:10px;border-radius:8px;
                          transition:width .5s ease;"></div>
            </div>""",
        unsafe_allow_html=True,
    )

    # Pomodoro dot counter
    dots = "🍅" * st.session_state.pomodoros_done + "⭕" * (4 - min(st.session_state.pomodoros_done, 4))
    st.markdown(f'<div class="pom-dots">{dots}</div>', unsafe_allow_html=True)
    st.caption(f"Pomodoros completed today: {st.session_state.pomodoros_done}")

    # ── Timer buttons ─────────────────────────────────────────────────────────
    b1, b2, b3 = st.columns(3)
    with b1:
        label = "⏸ Pause" if st.session_state.running else "▶ Start"
        if st.button(label, use_container_width=True):
            if st.session_state.running:
                pause_timer()
            else:
                start_timer()
            st.rerun()
    with b2:
        if st.button("🔄 Reset", use_container_width=True):
            reset_timer()
            st.rerun()
    with b3:
        flip_label = "☕ → Work" if mode == "break" else "☕ → Break"
        if st.button(flip_label, use_container_width=True):
            pause_timer()
            st.session_state.mode = "break" if mode == "work" else "work"
            reset_timer()
            st.rerun()

    st.markdown('<div class="glowline"></div>', unsafe_allow_html=True)

    # ──────────────────────────────────────────────────────────────────────────
    # SECTION 2 — CUSTOMIZE DURATIONS
    # ──────────────────────────────────────────────────────────────────────────
    with st.expander("⚙️ Customize Durations", expanded=False):
        cc1, cc2 = st.columns(2)
        with cc1:
            new_work = st.slider("🧠 Work (minutes)", 1, 60,
                                 st.session_state.work_mins, key="sl_work")
        with cc2:
            new_break = st.slider("☕ Break (minutes)", 1, 30,
                                  st.session_state.break_mins, key="sl_break")

        if st.button("✅ Apply Changes", use_container_width=True):
            st.session_state.work_mins  = new_work
            st.session_state.break_mins = new_break
            reset_timer()
            st.success(f"Set to {new_work} min work / {new_break} min break.")
            st.rerun()

    # ──────────────────────────────────────────────────────────────────────────
    # SECTION 3 — TASK MANAGEMENT
    # ──────────────────────────────────────────────────────────────────────────
    st.markdown("### 📋 Task Management")

    # Current active task
    if st.session_state.current_task:
        st.markdown(
            f'<div class="task-active">🎯 Active: {st.session_state.current_task}</div>',
            unsafe_allow_html=True,
        )
        tc1, tc2 = st.columns([3, 1])
        with tc1:
            if st.button("✅ Mark as Completed", use_container_width=True):
                st.session_state.completed_tasks.append(st.session_state.current_task)
                st.session_state.current_task = ""
                st.success("Task marked as complete!")
                st.rerun()
        with tc2:
            if st.button("❌ Clear", use_container_width=True):
                st.session_state.current_task = ""
                st.rerun()
    else:
        st.info("💡 No active task — add one below to track your focus.")

    # Add new task
    with st.form("task_form", clear_on_submit=True):
        new_task = st.text_input(
            "➕ New Task",
            placeholder="What are you working on?",
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button("Set as Active Task", use_container_width=True)
        if submitted:
            if new_task.strip():
                st.session_state.current_task = new_task.strip()
                st.success(f"Task set: **{new_task.strip()}**")
                st.rerun()
            else:
                st.warning("Please enter a task name.")

    # Completed tasks list
    if st.session_state.completed_tasks:
        with st.expander(f"✅ Completed Tasks ({len(st.session_state.completed_tasks)})",
                         expanded=False):
            for t in st.session_state.completed_tasks:
                st.markdown(f'<div class="task-done">✓ {t}</div>', unsafe_allow_html=True)
            if st.button("🗑️ Clear Completed", use_container_width=True):
                st.session_state.completed_tasks = []
                st.rerun()

    st.markdown('<div class="glowline"></div>', unsafe_allow_html=True)

    # ──────────────────────────────────────────────────────────────────────────
    # SECTION 4 — SESSION HISTORY
    # ──────────────────────────────────────────────────────────────────────────
    st.markdown("### 🕓 Session History")

    if st.session_state.history:
        df = pd.DataFrame(st.session_state.history)
        st.dataframe(df, use_container_width=True, hide_index=True)

        # Summary stats
        total_work = sum(
            int(r["⏱ Duration"].replace(" min",""))
            for r in st.session_state.history
            if r["📋 Mode"] == "Work"
        )
        sc1, sc2, sc3 = st.columns(3)
        sc1.metric("🍅 Pomodoros", st.session_state.pomodoros_done)
        sc2.metric("⏱ Total Focus", f"{total_work} min")
        sc3.metric("📋 Tasks Tracked",
                   len(set(r["🍅 Task"] for r in st.session_state.history if r["🍅 Task"] != "—")))

        if st.button("🗑️ Clear History", use_container_width=False):
            st.session_state.history = []
            st.session_state.pomodoros_done = 0
            st.rerun()
    else:
        st.markdown(
            '<div style="text-align:center;color:#4b5563;padding:1.5rem;">'
            '🍅 Complete your first Pomodoro to see history here.'
            '</div>',
            unsafe_allow_html=True,
        )

    # ──────────────────────────────────────────────────────────────────────────
    # AUTO-REFRESH while running
    # ──────────────────────────────────────────────────────────────────────────
    if st.session_state.running:
        time.sleep(1)
        st.rerun()

    # Footer
    st.markdown('<div class="glowline"></div>', unsafe_allow_html=True)
    st.markdown(
        '<div style="text-align:center;color:#374151;font-size:.75rem;">'
        '🍅 Podometer · Pomodoro Timer · Built with Streamlit'
        '</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
