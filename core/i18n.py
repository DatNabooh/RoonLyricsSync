from __future__ import annotations

SUPPORTED_LANGUAGES = ("fr", "en")

_language = "fr"

# Le français est la langue source : chaque clé est le texte français tel qu'écrit dans le code.
EN = {
    # Types de paroles
    "Aucune": "None",
    "Brut": "Plain",
    "Sync": "Synced",
    # Colonnes du tableau
    "Fichier": "File",
    "Artiste": "Artist",
    "Titre": "Title",
    "Format": "Format",
    "État actuel": "Current state",
    "Résultat trouvé": "Result found",
    "Action effectuée": "Action taken",
    # Modes de sortie, filtres, langues
    "Tags intégrés (recommandé pour Roon)": "Embedded tags (recommended for Roon)",
    "Fichier externe (.lrc / .txt)": "External file (.lrc / .txt)",
    "Les deux": "Both",
    "Tous": "All",
    "Écrits / simulés": "Written / simulated",
    "Introuvables et erreurs": "Not found and errors",
    "Ignorés": "Skipped",
    "Automatique (langue du système)": "Automatic (system language)",
    # Logique métier
    "Tags : {kind}": "Tags: {kind}",
    "{ext} : {kind}": "{ext}: {kind}",
    "{provider} désactivé pour cette session : {error}": "{provider} disabled for this session: {error}",
    "{provider} : {error}": "{provider}: {error}",
    "{provider} : erreur inattendue ({error})": "{provider}: unexpected error ({error})",
    "Annulé": "Cancelled",
    "Erreur": "Error",
    "Instrumental": "Instrumental",
    "Ignoré : piste instrumentale (d'après le titre)": "Skipped: instrumental track (from title)",
    "Ignoré : paroles synchronisées déjà présentes": "Skipped: synced lyrics already present",
    "Introuvable": "Not found",
    "Aucune recherche : artiste ou titre manquant": "No search: missing artist or title",
    "Métadonnées insuffisantes (artiste ou titre manquant)": "Insufficient metadata (missing artist or title)",
    "Aucune source de paroles active": "No active lyrics source",
    "Ignoré : piste instrumentale ({provider})": "Skipped: instrumental track ({provider})",
    "Recherche impossible : {details}": "Search failed: {details}",
    "Aucune version synchronisée — paroles existantes conservées": "No synced version — existing lyrics kept",
    "Aucune version synchronisée trouvée (paroles existantes conservées)":
        "No synced version found (existing lyrics kept)",
    "Aucune modification": "No change",
    "Aucune parole trouvée sur les sources actives": "No lyrics found on the active sources",
    "Ignoré : paroles brutes déjà présentes (aucune version synchronisée)":
        "Skipped: plain lyrics already present (no synced version)",
    "tag {field}": "tag {field}",
    "{target} : {error}": "{target}: {error}",
    "{prefix} : {targets} ← {details}": "{prefix}: {targets} ← {details}",
    "Simulé": "Simulated",
    "Écrit": "Written",
    "{kind}, {count} lignes, {provider}": "{kind}, {count} lines, {provider}",
    " — remplace les paroles brutes": " — replaces plain lyrics",
    " — remplace les paroles synchronisées existantes": " — replaces existing synced lyrics",
    "{action} | Échec : {reason}": "{action} | Failed: {reason}",
    "Échec : {reason}": "Failed: {reason}",
    "Erreur inattendue ({error})": "Unexpected error ({error})",
    # Réseau et fournisseurs
    "échec réseau après {count} tentative(s) ({error})": "network failure after {count} attempt(s) ({error})",
    "client HTTP non initialisé": "HTTP client not initialised",
    "réponse JSON invalide": "invalid JSON response",
    "HTTP {code} sur /api/search": "HTTP {code} on /api/search",
    "réponse inattendue": "unexpected response",
    "clé API invalide (401)": "invalid API key (401)",
    "quota de la clé API atteint (402)": "API key quota reached (402)",
    "statut API {status}": "API status {status}",
    "jeton d'accès invalide (401)": "invalid access token (401)",
    "HTTP {code} sur la recherche": "HTTP {code} on search",
    "HTTP {code} sur la page des paroles": "HTTP {code} on the lyrics page",
    # Fichiers et tags
    "Lecture des tags impossible ({error})": "Cannot read tags ({error})",
    "flux Ogg non reconnu": "unrecognised Ogg stream",
    "format non supporté : {fmt}": "unsupported format: {fmt}",
    "fichier en lecture seule": "read-only file",
    "écriture impossible ({error})": "write failed ({error})",
    "dossier non accessible en écriture ({error})": "folder not writable ({error})",
    "écriture du fichier externe impossible ({error})": "cannot write external file ({error})",
    # Aperçu
    "(aucune parole)": "(no lyrics)",
    "Aperçu des paroles": "Lyrics preview",
    "Résultat : {found}    ·    Action : {action}": "Result: {found}    ·    Action: {action}",
    "Paroles actuelles": "Current lyrics",
    "Tags": "Tags",
    "Paroles trouvées": "Lyrics found",
    "Fermer": "Close",
    "Ouvrir l'emplacement": "Open file location",
    "Copier les paroles trouvées": "Copy lyrics found",
    # Fenêtre principale
    "Synchronisation": "Sync",
    "Paramètres": "Settings",
    "Prêt": "Ready",
    "Paramètres enregistrés.": "Settings saved.",
    "Un traitement est en cours. Voulez-vous l'interrompre et quitter ?":
        "A job is running. Do you want to stop it and quit?",
    # Paramètres
    "Afficher": "Show",
    "Masquer": "Hide",
    "LRCLIB — source prioritaire": "LRCLIB — primary source",
    "Activer LRCLIB": "Enable LRCLIB",
    "Base ouverte de paroles synchronisées et brutes, sans clé API. "
    "Correspondance par artiste, titre, album et durée (tolérance ±3 s).":
        "Open database of synced and plain lyrics, no API key needed. "
        "Matched by artist, title, album and duration (±3 s tolerance).",
    "Genius — paroles brutes": "Genius — plain lyrics",
    "Activer Genius": "Enable Genius",
    "Jeton gratuit à créer sur "
    "<a href='https://genius.com/api-clients'>genius.com/api-clients</a>. "
    "Sans jeton, Genius est ignoré.":
        "Create a free token at "
        "<a href='https://genius.com/api-clients'>genius.com/api-clients</a>. "
        "Without a token, Genius is skipped.",
    "Musixmatch — synchronisées ou brutes selon la clé": "Musixmatch — synced or plain depending on the key",
    "Activer Musixmatch": "Enable Musixmatch",
    "Clé API": "API key",
    "Clé à obtenir sur <a href='https://developer.musixmatch.com'>developer.musixmatch.com</a>. "
    "Attention : le forfait gratuit ne renvoie en général qu'une partie (30 %) des paroles brutes "
    "et aucune version synchronisée.":
        "Get a key at <a href='https://developer.musixmatch.com'>developer.musixmatch.com</a>. "
        "Note: the free plan usually returns only part (30%) of the plain lyrics "
        "and no synced version.",
    "Lyrics.ovh — repli paroles brutes": "Lyrics.ovh — plain lyrics fallback",
    "Activer Lyrics.ovh": "Enable Lyrics.ovh",
    "Gratuit, sans clé API. Utilisé en dernier recours pour les paroles brutes.":
        "Free, no API key. Used as a last resort for plain lyrics.",
    "Réseau et performances": "Network and performance",
    "Molette de la souris ou flèches du clavier pour ajuster": "Use the mouse wheel or arrow keys to adjust",
    "Délai entre requêtes (par source) :": "Delay between requests (per source):",
    "Pistes traitées en parallèle :": "Tracks processed in parallel:",
    "Délai d'expiration :": "Timeout:",
    "Nouvelles tentatives :": "Retries:",
    "Le délai s'applique entre deux requêtes vers une même source, tous threads confondus. "
    "Les réponses HTTP 429 (Retry-After) et 5xx sont automatiquement retentées.":
        "The delay applies between two requests to the same source, across all threads. "
        "HTTP 429 (Retry-After) and 5xx responses are retried automatically.",
    "Interface": "Interface",
    "Langue :": "Language:",
    "Le changement de langue s'applique au prochain démarrage.": "Language changes apply on next launch.",
    "Fichier de configuration : {path}": "Configuration file: {path}",
    "Ouvrir le dossier": "Open folder",
    "Annuler les modifications": "Discard changes",
    "Enregistrer": "Save",
    "Impossible d'enregistrer la configuration :\n{error}": "Cannot save the configuration:\n{error}",
    "La nouvelle langue sera appliquée au prochain démarrage de l'application.":
        "The new language will be applied the next time the application starts.",
    # Onglet Synchronisation
    "Glissez-déposez vos dossiers de musique ici": "Drag and drop your music folders here",
    "Dossiers de la bibliothèque (analyse récursive)": "Library folders (recursive scan)",
    "Ajouter un dossier…": "Add folder…",
    "Retirer": "Remove",
    "Vider": "Clear",
    "Options": "Options",
    "Extension des fichiers externes pour les paroles non synchronisées":
        "File extension for external unsynced lyrics",
    "Mode simulation (Dry Run) — aucun fichier modifié": "Simulation mode (Dry Run) — no file modified",
    "Ignorer les pistes instrumentales": "Skip instrumental tracks",
    "Forcer la réécriture des paroles existantes": "Force rewrite of existing lyrics",
    "Les paroles synchronisées ne sont jamais remplacées par des paroles brutes.":
        "Synced lyrics are never replaced by plain lyrics.",
    "La réécriture forcée est activée : les paroles existantes seront remplacées.":
        "Force rewrite is on: existing lyrics will be replaced.",
    "Mode de sortie :": "Output mode:",
    "Fichier brut :": "Plain lyrics file:",
    "Analyser": "Scan",
    "Scanner les dossiers et afficher l'état actuel, sans recherche en ligne":
        "Scan the folders and show the current state, without searching online",
    "Stop": "Stop",
    "Double-cliquez sur une ligne pour comparer les paroles actuelles et trouvées":
        "Double-click a row to compare current and found lyrics",
    "Journal": "Log",
    "Afficher :": "Show:",
    "Exporter les introuvables (CSV)": "Export not found (CSV)",
    "Exporter (TXT)": "Export (TXT)",
    "Impossible d'enregistrer la configuration : {error}": "Cannot save the configuration: {error}",
    "Lancer la simulation": "Run simulation",
    "Lancer et écrire": "Run and write",
    "Choisir un dossier de musique": "Choose a music folder",
    "Ajoutez au moins un dossier à analyser.": "Add at least one folder to scan.",
    "Dossier introuvable, ignoré : {path}": "Folder not found, skipped: {path}",
    "Aucun des dossiers sélectionnés n'est accessible.": "None of the selected folders is accessible.",
    "Aucune source de paroles active. Vérifiez l'onglet Paramètres.":
        "No active lyrics source. Check the Settings tab.",
    "Le mode simulation est désactivé : les fichiers audio et/ou les fichiers externes "
    "seront modifiés.\n\nContinuer ?":
        "Simulation mode is off: audio files and/or external files will be modified.\n\nContinue?",
    "Analyse de {count} dossier(s)…": "Scanning {count} folder(s)…",
    "Analyse des dossiers…": "Scanning folders…",
    "Fichiers trouvés : {count}": "Files found: {count}",
    "{count} fichier(s) audio trouvé(s).": "{count} audio file(s) found.",
    "Analyse interrompue.": "Scan interrupted.",
    "Analyse terminée : {count} fichier(s).": "Scan complete: {count} file(s).",
    "Aucun fichier audio trouvé.": "No audio file found.",
    "simulation": "simulation",
    "écriture": "write",
    "Recherche des paroles ({mode}) — sources : {sources} — {threads} thread(s)":
        "Searching lyrics ({mode}) — sources: {sources} — {threads} thread(s)",
    "Recherche des paroles…": "Searching lyrics…",
    "Avertissement : {message}": "Warning: {message}",
    "Erreur — {path} : {reason}": "Error — {path}: {reason}",
    "Traitement interrompu : {done} / {total} piste(s) traitée(s).":
        "Processing interrupted: {done} / {total} track(s) processed.",
    "Traitement simulé : {total} piste(s).": "Simulation complete: {total} track(s).",
    "Traitement terminé : {total} piste(s).": "Processing complete: {total} track(s).",
    "Arrêt demandé… les requêtes en cours se terminent.": "Stop requested… finishing current requests.",
    "Arrêt en cours…": "Stopping…",
    "{count} fichier(s)": "{count} file(s)",
    "Sync : {synced}  ·  Brut : {plain}  ·  Instrumental : {instrumental}  ·  "
    "Ignorés : {skipped}  ·  Introuvables : {not_found}  ·  Erreurs : {errors}":
        "Synced: {synced}  ·  Plain: {plain}  ·  Instrumental: {instrumental}  ·  "
        "Skipped: {skipped}  ·  Not found: {not_found}  ·  Errors: {errors}",
    "  ·  Annulés : {count}": "  ·  Cancelled: {count}",
    "Aucun titre introuvable ou en erreur à exporter.": "No not-found or failed tracks to export.",
    "RoonLyricsSync_introuvables_{stamp}.{ext}": "RoonLyricsSync_not_found_{stamp}.{ext}",
    "Fichier CSV (*.csv)": "CSV file (*.csv)",
    "Fichier texte (*.txt)": "Text file (*.txt)",
    "Exporter les introuvables": "Export not found tracks",
    "Chemin": "Path",
    "Album": "Album",
    "Raison": "Reason",
    "Export impossible :\n{error}": "Export failed:\n{error}",
    "{count} entrée(s) exportée(s) vers {path}": "{count} entry(ies) exported to {path}",
    "Export enregistré : {path}": "Export saved: {path}",
    # Tableau
    "Source : {provider}": "Source: {provider}",
    "En attente": "Pending",
    "Recherche…": "Searching…",
    "Analysé": "Scanned",
}


def set_language(language: str) -> None:
    global _language
    _language = language if language in SUPPORTED_LANGUAGES else "fr"


def current_language() -> str:
    return _language


def tr(text: str, **values) -> str:
    if _language == "en":
        text = EN.get(text, text)
    return text.format(**values) if values else text
