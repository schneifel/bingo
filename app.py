import random
import string
import time

import streamlit as st
from supabase import create_client

# ============================================================
# CONFIG
# ============================================================

st.set_page_config(
    page_title="Bingo Live",
    page_icon="🎉",
    layout="wide",
)


# ============================================================
# SUPABASE
# ============================================================


@st.cache_resource
def get_supabase():
    return create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"],
    )


supabase = get_supabase()


# ============================================================
# SESSION STATE
# ============================================================

DEFAULT_WORDS = (
    "Innovation, KPI, Synergie, Risikoanalyse, Benchmark, "
    "Machine Learning, Power BI, SQL, Cloud, Digitalisierung, "
    "Strategie, Data Science, Agilität, Automatisierung, KI, "
    "Transformation, Leadership, Wachstum, Qualität, Teamwork, "
    "Effizienz, Nachhaltigkeit, Customer Experience"
)


def init_state():
    defaults = {
        "game_code": "",
        "player_id": "",
        "player_name": "",
        "grid_words": [],
        "clicked": [],
        "game_size": 5,
        "has_won": False,
        "role": "",
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_state()


# ============================================================
# HELPER FUNCTIONS
# ============================================================


def generate_game_code(length=6):
    chars = string.ascii_uppercase + string.digits

    while True:
        code = "".join(random.choices(chars, k=length))

        result = supabase.table("games").select("id").eq("code", code).execute()

        if not result.data:
            return code


def create_game(words, size):
    code = generate_game_code()

    shuffled_words = words.copy()
    random.shuffle(shuffled_words)

    grid_words = shuffled_words[: size * size]

    result = (
        supabase.table("games")
        .insert(
            {
                "code": code,
                "words": grid_words,
                "size": size,
                "status": "waiting",
            }
        )
        .execute()
    )

    if not result.data:
        raise Exception("Spiel konnte nicht erstellt werden.")

    return code


def get_game(code):
    if not code:
        return None

    result = (
        supabase.table("games").select("*").eq("code", code.upper()).limit(1).execute()
    )

    if not result.data:
        return None

    return result.data[0]


def start_game(code):
    (
        supabase.table("games")
        .update(
            {
                "status": "running",
            }
        )
        .eq("code", code)
        .execute()
    )


def finish_game(code):
    (
        supabase.table("games")
        .update(
            {
                "status": "finished",
            }
        )
        .eq("code", code)
        .execute()
    )


def reset_game(code):
    (supabase.table("winners").delete().eq("game_code", code).execute())

    (supabase.table("players").delete().eq("game_code", code).execute())

    (supabase.table("games").delete().eq("code", code).execute())


def add_player(code, name):
    player_id = "".join(
        random.choices(
            string.ascii_lowercase + string.digits,
            k=16,
        )
    )

    result = (
        supabase.table("players")
        .insert(
            {
                "game_code": code,
                "player_id": player_id,
                "name": name,
            }
        )
        .execute()
    )

    if not result.data:
        raise Exception("Spieler konnte nicht angelegt werden.")

    return player_id


def get_players(code):
    result = (
        supabase.table("players")
        .select("name, player_id")
        .eq("game_code", code)
        .order("created_at")
        .execute()
    )

    return result.data or []


def get_winners(code):
    result = (
        supabase.table("winners")
        .select("name, position, won_at")
        .eq("game_code", code)
        .order("position")
        .execute()
    )

    return result.data or []


def add_winner(code, player_id, name):
    winners = get_winners(code)

    # Maximal 3 Gewinner
    if len(winners) >= 3:
        return False

    # Spieler darf nur einmal gewinnen
    existing = (
        supabase.table("winners")
        .select("id")
        .eq("game_code", code)
        .eq("player_id", player_id)
        .limit(1)
        .execute()
    )

    if existing.data:
        return False

    position = len(winners) + 1

    result = (
        supabase.table("winners")
        .insert(
            {
                "game_code": code,
                "player_id": player_id,
                "name": name,
                "position": position,
                "won_at": time.time(),
            }
        )
        .execute()
    )

    return bool(result.data)


# ============================================================
# BINGO CHECK
# ============================================================


def check_bingo(clicked, size):

    matrix = [clicked[i * size : (i + 1) * size] for i in range(size)]

    # Zeilen
    for row in matrix:
        if all(row):
            return True

    # Spalten
    for col in range(size):
        if all(matrix[row][col] for row in range(size)):
            return True

    # Diagonale
    if all(matrix[i][i] for i in range(size)):
        return True

    # Gegen-Diagonale
    if all(matrix[i][size - 1 - i] for i in range(size)):
        return True

    return False


# ============================================================
# HEADER
# ============================================================

st.title("🎉 Bingo Live")

st.caption("Online Bingo – spiele gemeinsam mit Teilnehmern " "von überall.")


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.header("🎮 Bingo Live")

    if st.session_state.game_code:

        st.success(f"Spiel: **{st.session_state.game_code}**")

        if st.session_state.player_name:
            st.write(f"Spieler: **{st.session_state.player_name}**")

        st.divider()

        if st.button(
            "🚪 Spiel verlassen",
            use_container_width=True,
        ):

            for key in [
                "game_code",
                "player_id",
                "player_name",
                "grid_words",
                "clicked",
                "has_won",
                "role",
            ]:
                if key == "grid_words":
                    st.session_state[key] = []
                elif key == "clicked":
                    st.session_state[key] = []
                elif key == "has_won":
                    st.session_state[key] = False
                else:
                    st.session_state[key] = ""

            st.rerun()


# ============================================================
# HOME / CREATE OR JOIN
# ============================================================

if not st.session_state.game_code:

    st.subheader("Willkommen! 👋")

    tab1, tab2 = st.tabs(
        [
            "🎯 Spiel erstellen",
            "🚪 Spiel beitreten",
        ]
    )

    # --------------------------------------------------------
    # CREATE GAME
    # --------------------------------------------------------

    with tab1:

        st.write(
            "Erstelle ein neues Bingo-Spiel und teile "
            "anschließend den Spielcode mit deinen Teilnehmern."
        )

        host_name = st.text_input(
            "Dein Name",
            key="host_name",
        )

        words_input = st.text_area(
            "Bingo-Wörter",
            value=DEFAULT_WORDS,
            height=180,
        )

        size = st.slider(
            "Bingo-Größe",
            3,
            5,
            5,
        )

        create = st.button(
            "🎮 Neues Spiel erstellen",
            type="primary",
            use_container_width=True,
        )

        if create:

            host_name = host_name.strip()

            words = [word.strip() for word in words_input.split(",") if word.strip()]

            # Duplikate entfernen
            words = list(dict.fromkeys(words))

            required = size * size

            if not host_name:
                st.error("Bitte gib deinen Namen ein.")

            elif len(words) < required:
                st.error(
                    f"Du brauchst mindestens "
                    f"{required} verschiedene Wörter. "
                    f"Vorhanden: {len(words)}."
                )

            else:

                try:

                    code = create_game(
                        words,
                        size,
                    )

                    player_id = add_player(
                        code,
                        host_name,
                    )

                    st.session_state.game_code = code
                    st.session_state.player_id = player_id
                    st.session_state.player_name = host_name
                    st.session_state.role = "host"

                    st.success(f"Spiel **{code}** wurde erstellt!")

                    st.rerun()

                except Exception as e:

                    st.error(f"Fehler beim Erstellen: {e}")

    # --------------------------------------------------------
    # JOIN GAME
    # --------------------------------------------------------

    with tab2:

        st.write("Gib den Spielcode ein, den du vom Moderator " "bekommen hast.")

        join_code = st.text_input(
            "Spielcode",
            max_chars=6,
        ).upper()

        join_name = st.text_input(
            "Dein Name",
            key="join_name",
        )

        join = st.button(
            "🚪 Spiel beitreten",
            type="primary",
            use_container_width=True,
        )

        if join:

            join_name = join_name.strip()
            join_code = join_code.strip()

            if not join_code:
                st.error("Bitte gib einen Spielcode ein.")

            elif not join_name:
                st.error("Bitte gib deinen Namen ein.")

            else:

                game = get_game(join_code)

                if not game:

                    st.error("Dieses Spiel wurde nicht gefunden.")

                elif game["status"] == "finished":

                    st.error("Dieses Spiel ist bereits beendet.")

                else:

                    try:

                        player_id = add_player(
                            join_code,
                            join_name,
                        )

                        st.session_state.game_code = join_code
                        st.session_state.player_id = player_id
                        st.session_state.player_name = join_name
                        st.session_state.role = "player"

                        st.rerun()

                    except Exception as e:

                        st.error(f"Fehler beim Beitreten: {e}")


# ============================================================
# ACTIVE GAME
# ============================================================

else:

    code = st.session_state.game_code

    game = get_game(code)

    if not game:

        st.error("Das Spiel existiert nicht mehr.")

        st.stop()

    size = game["size"]
    words = game["words"]
    status = game["status"]

    # --------------------------------------------------------
    # GAME HEADER
    # --------------------------------------------------------

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Spiel",
            code,
        )

    with col2:
        st.metric(
            "Spieler",
            len(get_players(code)),
        )

    with col3:
        st.metric(
            "Status",
            {
                "waiting": "⏳ Warten",
                "running": "🟢 Läuft",
                "finished": "🏁 Beendet",
            }.get(status, status),
        )

    st.divider()

    # --------------------------------------------------------
    # HOST CONTROLS
    # --------------------------------------------------------

    if st.session_state.role == "host":

        st.subheader("🎛️ Moderator")

        if status == "waiting":

            st.info(
                "Warte auf deine Mitspieler. "
                "Wenn alle bereit sind, kannst du das "
                "Spiel starten."
            )

            if st.button(
                "▶️ Bingo starten",
                type="primary",
                use_container_width=True,
            ):

                start_game(code)
                st.rerun()

        elif status == "running":

            st.success("🟢 Das Bingo läuft!")

            if st.button(
                "🏁 Spiel beenden",
                use_container_width=True,
            ):

                finish_game(code)
                st.rerun()

        elif status == "finished":

            st.warning("Das Spiel ist beendet.")

            if st.button(
                "🆕 Neues Spiel erstellen",
                use_container_width=True,
            ):

                reset_game(code)

                for key in [
                    "game_code",
                    "player_id",
                    "player_name",
                    "grid_words",
                    "clicked",
                    "has_won",
                    "role",
                ]:
                    if key == "grid_words":
                        st.session_state[key] = []
                    elif key == "clicked":
                        st.session_state[key] = []
                    elif key == "has_won":
                        st.session_state[key] = False
                    else:
                        st.session_state[key] = ""

                st.rerun()

        st.divider()

    # --------------------------------------------------------
    # PARTICIPANTS
    # --------------------------------------------------------

    st.subheader("👥 Teilnehmer")

    players = get_players(code)

    if players:

        player_names = [player["name"] for player in players]

        st.write(" · ".join(f"**{name}**" for name in player_names))

    else:

        st.info("Noch keine Teilnehmer.")

    # --------------------------------------------------------
    # WAITING
    # --------------------------------------------------------

    if status == "waiting":

        st.info("⏳ Das Spiel wurde erstellt. " "Der Moderator muss es starten.")

        st.subheader("📢 Spielcode")

        st.code(
            code,
            language=None,
        )

        st.markdown(f"""
### 📱 Teilnehmer einladen

Schicke deinen Teilnehmern diese Adresse:

**{st.context.url}**

Dazu benötigen sie den Spielcode:

**{code}**
""")

    # --------------------------------------------------------
    # RUNNING
    # --------------------------------------------------------

    elif status == "running":

        st.subheader(f"🎯 Bingo für {st.session_state.player_name}")

        # First load of the player's card
        if not st.session_state.grid_words:

            st.session_state.grid_words = words.copy()

            st.session_state.clicked = [False for _ in range(size * size)]

        # ----------------------------------------------------
        # BINGO GRID
        # ----------------------------------------------------

        cols = st.columns(size)

        for row in range(size):

            for col in range(size):

                index = row * size + col

                word = st.session_state.grid_words[index]

                with cols[col]:

                    if st.session_state.clicked[index]:

                        label = f"✅ {word}"

                    else:

                        label = word

                    if st.button(
                        label,
                        key=f"cell_{index}",
                        use_container_width=True,
                    ):

                        st.session_state.clicked[index] = not st.session_state.clicked[
                            index
                        ]

                        st.rerun()

        # ----------------------------------------------------
        # CHECK BINGO
        # ----------------------------------------------------

        if check_bingo(
            st.session_state.clicked,
            size,
        ):

            if not st.session_state.has_won:

                st.session_state.has_won = True

                added = add_winner(
                    code,
                    st.session_state.player_id,
                    st.session_state.player_name,
                )

                if added:

                    winners = get_winners(code)

                    position = len(winners)

                    if position == 1:
                        st.balloons()
                        st.success("🥇 BINGO! Du bist Platz 1!")

                    elif position == 2:
                        st.success("🥈 BINGO! Du bist Platz 2!")

                    elif position == 3:
                        st.success("🥉 BINGO! Du bist Platz 3!")

                else:

                    st.info(
                        "🎉 BINGO! Die ersten drei " "Plätze sind bereits vergeben."
                    )

            else:

                st.success("🎉 Du hast bereits BINGO!")

        else:

            selected = sum(st.session_state.clicked)

            total = size * size

            st.info(f"Markiert: **{selected}/{total}**")

    # --------------------------------------------------------
    # FINISHED
    # --------------------------------------------------------

    elif status == "finished":

        st.subheader("🏁 Spiel beendet")

        st.success("Das Bingo ist beendet.")

    # --------------------------------------------------------
    # WINNERS
    # --------------------------------------------------------

    st.divider()

    st.subheader("🏆 Gewinner")

    winners = get_winners(code)

    if not winners:

        st.info("Noch kein Gewinner.")

    else:

        for winner in winners:

            position = winner["position"]
            name = winner["name"]

            if position == 1:
                medal = "🥇"
            elif position == 2:
                medal = "🥈"
            else:
                medal = "🥉"

            st.write(f"{medal} **Platz {position}: {name}**")


# ============================================================
# AUTO REFRESH
# ============================================================

time.sleep(2)
st.rerun()
