
import streamlit as st
import sqlite3
import hashlib
import secrets
import io
from datetime import datetime
import pandas as pd
import plotly.express as px
import time
import streamlit.components.v1 as components
# =====================================================
# MINDCARE AI 2.1 - PREMIUM WELLNESS STUDIO
# =====================================================

st.set_page_config(
    page_title="MindCare AI 2.1",
    page_icon="💜",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_NAME = "mindcare.db"
MODEL_ID = "j-hartmann/emotion-english-distilroberta-base"

# =====================================================
# PREMIUM DARK THEME
# =====================================================

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #0b0914, #171126, #100d1d);
    color: #f4efff;
}
[data-testid="stSidebar"] {
    background: #171126;
    border-right: 1px solid #35234e;
}
h1, h2, h3 {
    color: #e8d5ff !important;
}
p, label, span {
    color: #e4dcef;
}
.hero {
    background: linear-gradient(120deg, #38205b, #211537);
    border: 1px solid #68469a;
    padding: 32px;
    border-radius: 22px;
    margin-bottom: 25px;
}
.hero h1 {
    font-size: 38px;
    margin-bottom: 10px;
}
.hero p {
    color: #d7c5ed;
    font-size: 16px;
}
.panel {
    background: #211a32;
    border: 1px solid #403054;
    padding: 20px;
    border-radius: 16px;
    margin-bottom: 14px;
}
.small-muted {
    color: #b8a9ca;
    font-size: 13px;
}
div.stButton > button {
    background: linear-gradient(90deg, #9657ed, #673ac1);
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 18px;
    font-weight: 600;
}
div.stButton > button:hover {
    background: #aa75f5;
    color: white;
    border: none;
}
input, textarea {
    border-radius: 9px !important;
}
[data-testid="stMetric"] {
    background: #211a32;
    border: 1px solid #403054;
    padding: 16px;
    border-radius: 14px;
}
</style>
""", unsafe_allow_html=True)


# =====================================================
# DATABASE
# =====================================================

def get_connection():
    return sqlite3.connect(DB_NAME)


def initialize_database():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS moods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            date TEXT NOT NULL,
            mood TEXT NOT NULL,
            energy TEXT NOT NULL,
            influences TEXT,
            note TEXT
        )
    """)

    conn.commit()
    conn.close()


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200000
    ).hex()


def register_user(username, password):
    username = username.strip().lower()

    if len(username) < 3:
        return False, "Username must have at least 3 characters."

    if len(password) < 8:
        return False, "Password must have at least 8 characters."

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users VALUES (?, ?, ?)",
            (username, password_hash, salt)
        )
        conn.commit()
        return True, "Account created successfully."
    except sqlite3.IntegrityError:
        return False, "This username already exists."
    finally:
        conn.close()


def authenticate_user(username, password):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT password_hash, salt FROM users WHERE username=?",
        (username.strip().lower(),)
    )

    user = cur.fetchone()
    conn.close()

    if not user:
        return False

    stored_hash, salt = user
    return secrets.compare_digest(
        stored_hash,
        hash_password(password, salt)
    )


# =====================================================
# MOOD FUNCTIONS
# =====================================================

def save_mood(username, mood, energy, influences, note):
    conn = get_connection()

    conn.execute("""
        INSERT INTO moods
        (username, date, mood, energy, influences, note)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        username,
        datetime.now().strftime("%Y-%m-%d %H:%M"),
        mood,
        energy,
        ", ".join(influences),
        note
    ))

    conn.commit()
    conn.close()


def get_moods(username):
    conn = get_connection()

    df = pd.read_sql_query(
        "SELECT date, mood, energy, influences, note "
        "FROM moods WHERE username=? ORDER BY date",
        conn,
        params=(username,)
    )

    conn.close()
    return df


# =====================================================
# AI MODEL - OPTIONAL
# =====================================================

@st.cache_resource(show_spinner="Loading AI emotion model...")
def load_ai_model():
    from transformers import pipeline

    return pipeline(
        "text-classification",
        model=MODEL_ID,
        top_k=3
    )


def fallback_analysis(text):
    """Basic fallback when the pretrained model is unavailable."""

    keywords = {
        "joy": [
            "happy", "great", "excited", "wonderful",
            "love", "good", "amazing", "proud"
        ],
        "sadness": [
            "sad", "lonely", "cry", "upset",
            "unhappy", "disappointed"
        ],
        "anger": [
            "angry", "frustrated", "annoyed",
            "irritated", "mad"
        ],
        "fear": [
            "afraid", "scared", "worried",
            "nervous", "anxious"
        ],
        "surprise": [
            "surprised", "unexpected", "shocked"
        ],
        "love": [
            "caring", "grateful", "affection",
            "thankful"
        ]
    }

    text = text.lower()
    scores = {}

    for emotion, words in keywords.items():
        scores[emotion] = sum(
            1 for word in words if word in text
        )

    if max(scores.values()) == 0:
        return [("Neutral / unclear", 0.0)]

    total = sum(scores.values())

    return sorted(
        [
            (emotion.title(), score / total)
            for emotion, score in scores.items()
            if score > 0
        ],
        key=lambda x: x[1],
        reverse=True
    )[:3]


def analyse_journal(journal):
    """
    Try the Hugging Face model.
    If unavailable, use the basic fallback.
    """

    try:
        model = load_ai_model()
        result = model(journal[:1200])[0]

        return [
            (
                item["label"].replace("_", " ").title(),
                item["score"]
            )
            for item in result
        ], "AI model"

    except Exception:
        return fallback_analysis(journal), "Fallback keyword analysis"


# =====================================================
# WELLNESS SUGGESTIONS
# =====================================================

def wellness_suggestion(mood):
    suggestions = {
        "Very low": [
            "Take a gentle break.",
            "Consider speaking with someone you trust.",
            "Try a short breathing exercise."
        ],
        "Low": [
            "Do one small task at your own pace.",
            "Take a short walk if comfortable.",
            "Give yourself permission to rest."
        ],
        "Okay": [
            "Maintain a balanced routine.",
            "Notice one thing you appreciate today.",
            "Take a mindful pause."
        ],
        "Good": [
            "Celebrate a small achievement.",
            "Share a positive moment with someone.",
            "Continue your healthy routine."
        ],
        "Very good": [
            "Enjoy this positive moment.",
            "Write down what helped today.",
            "Share your happiness with someone."
        ]
    }

    return suggestions.get(mood, suggestions["Okay"])


# =====================================================
# INITIALIZE APP
# =====================================================

initialize_database()

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "username" not in st.session_state:
    st.session_state.username = ""

if "journal_result" not in st.session_state:
    st.session_state.journal_result = None


# =====================================================
# LOGIN AND REGISTRATION
# =====================================================

def authentication_screen():

    st.markdown("""
    <div class="hero">
        <p><b>MIN DCARE AI · WELLNESS STUDIO</b></p>
        <h1>A calmer space to check in with yourself.</h1>
        <p>
        Your personal space for mood awareness,
        reflection and mindful pauses.
        </p>
    </div>
    """.replace("MIN DCARE", "MINDCARE"), unsafe_allow_html=True)

    left, right = st.columns([1, 1.15], gap="large")

    with left:
        st.markdown("## ✨ Your everyday wellness toolkit")
        st.markdown("""
        - 🌤️ Mood check-ins
        - 📊 Personal mood analytics
        - ✍️ AI journal reflection
        - 🌿 Guided breathing
        - ✨ Wellness suggestions
        - 🤝 Support resources
        """)

        st.info(
            "A student wellness prototype designed around "
            "SDG 3: Good Health and Well-being."
        )

    with right:
        st.markdown("## Welcome to MindCare")

        tab1, tab2 = st.tabs(["Sign in", "Create account"])

        with tab1:
            username = st.text_input(
                "Username",
                key="login_username"
            )

            password = st.text_input(
                "Password",
                type="password",
                key="login_password"
            )

            if st.button("Sign in", use_container_width=True):

                if authenticate_user(username, password):
                    st.session_state.logged_in = True
                    st.session_state.username = username.strip().lower()
                    st.rerun()
                else:
                    st.error("Incorrect username or password.")

        with tab2:
            new_username = st.text_input(
                "Choose username",
                key="register_username"
            )

            new_password = st.text_input(
                "Create password",
                type="password",
                key="register_password"
            )

            confirm_password = st.text_input(
                "Confirm password",
                type="password",
                key="confirm_password"
            )

            if st.button("Create account", use_container_width=True):

                if new_password != confirm_password:
                    st.error("Passwords do not match.")

                else:
                    success, message = register_user(
                        new_username,
                        new_password
                    )

                    if success:
                        st.success(message + " Please sign in.")
                    else:
                        st.error(message)

    st.caption(
        "Use a unique password. This is a local student prototype, "
        "not a production authentication system."
    )


# =====================================================
# MAIN DASHBOARD
# =====================================================

def main_dashboard():

    username = st.session_state.username

    with st.sidebar:
        st.markdown("## 💜 MindCare AI")
        st.caption("WELLNESS STUDIO · VERSION 2.1")
        st.divider()

        page = st.radio(
            "Navigation",
            [
                "Overview",
                "Mood check-in",
                "AI reflection",
                "Breathing space",
                "Mood analytics",
                "Wellness suggestions",
                "Support resources"
            ]
        )

        st.divider()
        st.write("Signed in as")
        st.markdown(f"**{username}**")

        if st.button("Log out", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.username = ""
            st.session_state.journal_result = None
            st.rerun()

    df = get_moods(username)

    # -------------------------------------------------
    # OVERVIEW
    # -------------------------------------------------

    if page == "Overview":

        st.markdown("""
        <div class="hero">
            <p>MINDCARE AI · PERSONAL WELLNESS DASHBOARD</p>
            <h1>Your well-being matters. 💜</h1>
            <p>
            A gentle place to understand your mood,
            reflect and take mindful pauses.
            </p>
        </div>
        """, unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)

        col1.metric("Mood check-ins", len(df))
        col2.metric(
            "Latest mood",
            df.iloc[-1]["mood"] if not df.empty else "Not recorded"
        )
        col3.metric("Wellness tools", "6")

        st.markdown("## ✨ Your wellness toolkit")

        cards = st.columns(3)

        card_content = [
            ("🌤️", "Mood awareness", "Record how you feel."),
            ("🧠", "AI reflection", "Explore emotion patterns in text."),
            ("🌿", "Mindful breathing", "Take a gentle breathing pause.")
        ]

        for col, (emoji, title, description) in zip(cards, card_content):
            with col:
                st.markdown(f"""
                <div class="panel">
                    <h2>{emoji}</h2>
                    <h3>{title}</h3>
                    <p class="small-muted">{description}</p>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("## 🌱 A gentle reminder")
        st.info(
            "You do not need to feel positive all the time. "
            "Notice your feelings without judging yourself."
        )

        st.caption(
            "Your mood records are stored in the local MindCare database."
        )

    # -------------------------------------------------
    # MOOD CHECK-IN
    # -------------------------------------------------

    elif page == "Mood check-in":

        st.markdown("## 🌤️ Daily mood check-in")
        st.write("Take a moment to notice how you feel.")

        with st.form("mood_form"):

            mood = st.select_slider(
                "How is your mood right now?",
                options=[
                    "Very low",
                    "Low",
                    "Okay",
                    "Good",
                    "Very good"
                ],
                value="Okay"
            )

            energy = st.select_slider(
                "How is your energy?",
                options=[
                    "Very low",
                    "Low",
                    "Medium",
                    "High"
                ],
                value="Medium"
            )

            influences = st.multiselect(
                "What may be influencing your day?",
                [
                    "Studies/work",
                    "Family",
                    "Friends",
                    "Health",
                    "Sleep",
                    "Finances",
                    "Personal goals",
                    "Other"
                ]
            )

            note = st.text_area(
                "Short note (optional)",
                max_chars=500,
                placeholder="Write a little about your day..."
            )

            submitted = st.form_submit_button(
                "Save mood check-in"
            )

            if submitted:
                save_mood(
                    username,
                    mood,
                    energy,
                    influences,
                    note
                )

                st.success("Your mood check-in has been saved.")
                st.rerun()

        st.caption(
            "This check-in is for personal reflection, not clinical assessment."
        )

    # -------------------------------------------------
    # AI REFLECTION
    # -------------------------------------------------

    elif page == "AI reflection":

        st.markdown("## 🧠 AI journal reflection")

        st.write(
            "Write a few sentences about your day. "
            "Avoid names and identifying details."
        )

        journal = st.text_area(
            "Your journal",
            height=180,
            max_chars=1500,
            placeholder="Today I felt..."
        )

        st.caption(
            "The emotion model estimates patterns in text. "
            "It cannot diagnose a mental-health condition."
        )

        if st.button(
            "Analyse my reflection",
            disabled=len(journal.strip()) < 8
        ):

            crisis_terms = [
                "kill myself",
                "end my life",
                "suicide",
                "want to die",
                "hurt myself",
                "self harm",
                "can't keep myself safe",
                "cannot keep myself safe",
                "आत्महत्या",
                "खुद को मार"
            ]

            if any(
                term in journal.lower()
                for term in crisis_terms
            ):
                st.error(
                    "Your words may indicate that immediate "
                    "human support is important."
                )

                st.markdown("""
                **India support resources**

                - Tele-MANAS: Call **14416**
                - Immediate danger: Call **112**
                - Reach out to a trusted person or visit the nearest emergency department.
                """)

            with st.spinner("Exploring your reflection..."):
                results, method = analyse_journal(journal)

            st.markdown("### Reflection results")

            st.caption(f"Analysis method: {method}")

            for emotion, score in results:
                st.write(
                    f"**{emotion}** — {score * 100:.1f}%"
                )

                if score > 0:
                    st.progress(min(float(score), 1.0))

            st.info(
                "These results are estimates based on wording. "
                "They are not diagnoses or medical advice."
            )

            st.markdown("### 💜 Gentle next steps")

            st.write("- Identify one thing within your control.")
            st.write("- Consider talking with someone you trust.")
            st.write("- Take a short break if you need one.")
            st.write("- Try the guided breathing exercise.")

        st.caption(
            "Journal text is processed for this reflection only "
            "and is not saved in your mood history. "
            "Avoid entering sensitive personal information."
        )

    # -------------------------------------------------
    # BREATHING SPACE
    # -------------------------------------------------

    
    # -------------------------------------------------
    # BREATHING SPACE - LIVE GUIDED TIMER
    # -------------------------------------------------

    elif page == "Breathing space":

        st.markdown("## 🌿 MindCare Breathing Studio")
        st.write("Slow down, relax and follow the breathing circle.")

        practice = st.selectbox(
            "Choose your breathing technique",
            ["Calm breathing", "Box breathing"]
        )

        duration = st.selectbox(
            "Choose session duration",
            ["1 minute", "2 minutes", "5 minutes"]
        )

        total_seconds = {
            "1 minute": 60,
            "2 minutes": 120,
            "5 minutes": 300
        }[duration]

        if practice == "Calm breathing":
            phases = [
                ("BREATHE IN", 4, "Breathe in gently"),
                ("BREATHE OUT", 6, "Breathe out slowly")
            ]
        else:
            phases = [
                ("BREATHE IN", 4, "Breathe in gently"),
                ("HOLD", 4, "Hold only if comfortable"),
                ("BREATHE OUT", 4, "Breathe out gently"),
                ("PAUSE", 4, "Rest before the next breath")
            ]

        st.markdown("""
        <style>
        .breath-card {
            background: linear-gradient(145deg,#302047,#171326);
            border: 1px solid #7954a8;
            border-radius: 24px;
            padding: 28px;
            text-align: center;
        }
        .breath-circle {
            width: 170px;
            height: 170px;
            margin: 25px auto;
            border-radius: 50%;
            background: radial-gradient(circle,#c4a0ff,#8252c7,#432b68);
            box-shadow: 0 0 45px rgba(161,111,238,.5);
            animation: breathe 10s ease-in-out infinite;
        }
        @keyframes breathe {
            0%, 40% { transform: scale(.75); opacity:.75; }
            100% { transform: scale(1.15); opacity:1; }
        }
        </style>
        """, unsafe_allow_html=True)

        st.info(
            "Keep your breathing gentle and comfortable. "
            "Stop if you feel dizzy or uncomfortable."
        )

        if st.button("▶ Start breathing session", use_container_width=True):

            timer_placeholder = st.empty()
            circle_placeholder = st.empty()
            progress_placeholder = st.empty()
            status_placeholder = st.empty()

            elapsed = 0
            phase_index = 0

            while elapsed < total_seconds:

                phase_name, phase_duration, instruction = phases[phase_index]

                for remaining in range(phase_duration, 0, -1):

                    if elapsed >= total_seconds:
                        break

                    timer_placeholder.markdown(
                        f"""
                        <div class="breath-card">
                            <div style="color:#c7a5ff;letter-spacing:3px;">
                                GUIDED BREATHING
                            </div>
                            <div style="font-size:30px;font-weight:700;margin-top:15px;">
                                {phase_name}
                            </div>
                            <div style="font-size:65px;font-weight:700;color:#d7baff;">
                                {remaining}
                            </div>
                            <div style="font-size:17px;color:#cbbde0;">
                                {instruction}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

                    circle_placeholder.markdown(
                        """
                        <div style="display:flex;justify-content:center;">
                            <div style="
                                width:150px;height:150px;border-radius:50%;
                                background:radial-gradient(circle,#d3b5ff,#8653ce);
                                box-shadow:0 0 45px #8958cb;
                            "></div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

                    progress_placeholder.progress(
                        min(elapsed / total_seconds, 1.0),
                        text=f"Session progress: {elapsed}/{total_seconds} seconds"
                    )

                    time.sleep(1)
                    elapsed += 1

                phase_index = (phase_index + 1) % len(phases)

            progress_placeholder.progress(1.0, text="Session complete!")

            timer_placeholder.success(
                "💜 Wonderful! You completed your breathing session."
            )

            circle_placeholder.empty()

            status_placeholder.balloons()

        st.caption(
            "The timer runs in real time. Keep your eyes comfortable "
            "and follow the prompts at your own pace."
        )


    # -------------------------------------------------
    # MOOD ANALYTICS
    # -------------------------------------------------

    elif page == "Mood analytics":

        st.markdown("## 📊 Personal mood analytics")

        if df.empty:

            st.info(
                "No mood entries yet. "
                "Complete your first mood check-in to see analytics."
            )

        else:

            order = [
                "Very low",
                "Low",
                "Okay",
                "Good",
                "Very good"
            ]

            df["score"] = df["mood"].map({
                mood: i + 1
                for i, mood in enumerate(order)
            })

            a, b = st.columns(2)

            a.metric("Total check-ins", len(df))
            b.metric("Latest mood", df.iloc[-1]["mood"])

            fig = px.line(
                df,
                x="date",
                y="score",
                markers=True,
                title="Your mood trend",
                range_y=[0, 6]
            )

            fig.update_yaxes(
                tickmode="array",
                tickvals=[1, 2, 3, 4, 5],
                ticktext=order
            )

            fig.update_layout(
                paper_bgcolor="#211a32",
                plot_bgcolor="#211a32",
                font_color="#eee5fa"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            st.markdown("### Mood history")

            display_df = df.drop(columns=["score"])

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True
            )

            output = io.StringIO()
            display_df.to_csv(output, index=False)

            st.download_button(
                "Download mood history CSV",
                output.getvalue(),
                file_name="mindcare_mood_history.csv",
                mime="text/csv"
            )

            if st.button("Clear all my mood history"):

                conn = get_connection()

                conn.execute(
                    "DELETE FROM moods WHERE username=?",
                    (username,)
                )

                conn.commit()
                conn.close()

                st.success("Mood history cleared.")
                st.rerun()

    # -------------------------------------------------
    # WELLNESS SUGGESTIONS
    # -------------------------------------------------

    elif page == "Wellness suggestions":

        st.markdown("## ✨ Wellness suggestions")

        selected_mood = st.selectbox(
            "Choose how you are feeling",
            [
                "Very low",
                "Low",
                "Okay",
                "Good",
                "Very good"
            ]
        )

        st.markdown("### Suggestions for you")

        for suggestion in wellness_suggestion(selected_mood):
            st.markdown(f"""
            <div class="panel">
                💜 {suggestion}
            </div>
            """, unsafe_allow_html=True)

        st.caption(
            "These are general wellness ideas, not personalised medical advice."
        )

    # -------------------------------------------------
    # SUPPORT RESOURCES
    # -------------------------------------------------

    elif page == "Support resources":

        st.markdown("## 🤝 Support and trusted resources")

        st.write(
            "Technology can support reflection, "
            "but human connection and professional care matter."
        )

        st.markdown("### 🇮🇳 Tele-MANAS")

        st.markdown(
            "**Call 14416** for India's Tele-MANAS "
            "mental-health support service."
        )

        st.markdown(
            "[Official Tele-MANAS website](https://telemanas.mohfw.gov.in/)"
        )

        st.markdown("### 🚨 Immediate danger")

        st.error(
            "If you or someone else is in immediate danger, "
            "call 112 in India or visit the nearest emergency department."
        )

        st.markdown("### Everyday support")

        st.write("- Speak with a trusted friend or family member.")
        st.write("- Consider contacting a qualified counsellor.")
        st.write("- Ask for professional support when needed.")


# =====================================================
# APPLICATION ENTRY POINT
# =====================================================

if st.session_state.logged_in:
    main_dashboard()
else:
    authentication_screen()

st.divider()

st.caption(
    "MindCare AI 2.1 | SDG 3: Good Health and Well-being | "
    "Educational student prototype — not a medical or crisis-care service."
)
