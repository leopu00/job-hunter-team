"""The deterministic goal-stop notice, in the seven product languages."""
import sys
from pathlib import Path

TEXT = {
    "en": ("{done} scored positions of {target}; {spent} spent. The team is paused. ", "The goal is reached.", "No new score in 30 active minutes. How would you like to continue?", "The spending brake stopped the team before the goal.", "unknown"),
    "it": ("{done} posizioni con punteggio su {target}; {spent} spesi. La squadra è in pausa. ", "Obiettivo raggiunto.", "Nessun nuovo punteggio in 30 minuti di lavoro attivo. Come vuoi proseguire?", "Il freno di spesa ha fermato la squadra prima dell’obiettivo.", "non so"),
    "de": ("{done} bewertete Stellen von {target}; {spent} ausgegeben. Das Team ist pausiert. ", "Ziel erreicht.", "Seit 30 aktiven Minuten keine neue Bewertung. Wie möchtest du fortfahren?", "Die Ausgabenbremse hat das Team vor dem Ziel gestoppt.", "unbekannt"),
    "es": ("{done} puestos puntuados de {target}; {spent} gastados. El equipo está en pausa. ", "Objetivo alcanzado.", "Sin nuevas puntuaciones en 30 minutos de trabajo activo. ¿Cómo quieres continuar?", "El freno de gasto ha detenido al equipo antes del objetivo.", "desconocido"),
    "fr": ("{done} postes notés sur {target} ; {spent} dépensés. L’équipe est en pause. ", "Objectif atteint.", "Aucune nouvelle note en 30 minutes de travail actif. Comment souhaitez-vous continuer ?", "Le frein de dépenses a arrêté l’équipe avant l’objectif.", "inconnu"),
    "hu": ("{done} pontozott állás a kért {target} közül; elköltve: {spent}. A csapat szünetel. ", "A cél teljesült.", "30 aktív perc óta nincs új pontszám. Hogyan folytassuk?", "A kiadási fék a cél előtt leállította a csapatot.", "ismeretlen"),
    "pt": ("{done} vagas pontuadas de {target}; {spent} gastos. A equipa está em pausa. ", "Objetivo atingido.", "Sem novas pontuações em 30 minutos de trabalho ativo. Como queres continuar?", "O travão de despesas parou a equipa antes do objetivo.", "desconhecido"),
}


def sentence(config, goal, usd):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import i18n
    language = i18n._resolve_lang()
    head, reached, stalled, budget, unknown = TEXT.get(language, TEXT["en"])
    money = unknown if usd is None else ("%.2f USD" % usd)
    if language != "en":
        money = money.replace(".", ",")
    return head.format(done=goal["produced"], target=goal["target"], spent=money) + (
        reached if goal["state"] == "reached" else stalled if goal["state"] == "stalled" else budget)
