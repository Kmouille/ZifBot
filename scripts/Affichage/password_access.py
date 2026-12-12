import hashlib   # fabrique l'empreinte (le "hash") du mot de passe
import hmac      # sert uniquement à comparer deux empreintes en toute sécurité
import json
import os

import customtkinter as ctk
import scripts.Affichage.theme as t

MAX_TENTATIVES = 5
MIN_LONGUEUR = 4   # longueur minimale d'un nouveau mot de passe

# Nombre de répétitions du calcul : plus il est grand, plus un attaquant est ralenti.
# 200 000 prend environ 0,1 s sur un PC normal.
ITERATIONS = 200_000


def _data_dir():
    """Dossier où l'appli range ses données (ex. C:\\Users\\vous\\AppData\\Roaming\\ZifBot).

    Pourquoi pas "à côté du script" ? Une fois transformé en .exe, le dossier du script
    est temporaire et effacé à la fermeture : le mot de passe serait perdu à chaque fois.
    """
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, "ZifBot")
    os.makedirs(path, exist_ok=True)   # crée le dossier s'il n'existe pas encore
    return path


AUTH_PATH = os.path.join(_data_dir(), "auth.json")


# ══════════════════════════════════════════════════════════════════════
#  PARTIE 1 : les fonctions de hachage (aucun rapport avec l'interface)
# ══════════════════════════════════════════════════════════════════════

def hash_password(password, salt, iterations=ITERATIONS):
    """Transforme un mot de passe (texte) en empreinte (octets).

    - password.encode() : hashlib travaille sur des octets, pas sur du texte
    - salt : valeur aléatoire ajoutée au mot de passe avant le calcul
    - le même mot de passe + le même sel donnent TOUJOURS la même empreinte
    """
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)


def save_password(password):
    """Crée auth.json à partir d'un mot de passe."""
    salt = os.urandom(16)  # 16 octets aléatoires : le sel
    data = {
        # .hex() transforme les octets en texte, car JSON ne sait stocker que du texte
        "salt": salt.hex(),
        "hash": hash_password(password, salt).hex(),
        "iterations": ITERATIONS,
    }
    with open(AUTH_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_auth():
    """Lit auth.json et renvoie (sel, empreinte, nombre d'itérations)."""
    try:
        with open(AUTH_PATH, encoding="utf-8") as f:
            data = json.load(f)
        # bytes.fromhex() fait le chemin inverse de .hex() : texte -> octets
        return bytes.fromhex(data["salt"]), bytes.fromhex(data["hash"]), data["iterations"]
    except (OSError, ValueError, KeyError) as exc:
        raise RuntimeError(
            f"auth.json illisible ({type(exc).__name__}) : supprimez {AUTH_PATH} pour recréer le mot de passe"
        ) from exc


# ══════════════════════════════════════════════════════════════════════
#  PARTIE 2 : l'écran (interface customtkinter)
#  Même classe pour les deux cas :
#    - auth.json n'existe pas -> mode "création" (premier lancement)
#    - auth.json existe       -> mode "vérification"
# ══════════════════════════════════════════════════════════════════════

class Verification:

    def __init__(self, master, on_success=None):
        self.master = master
        self.on_success = on_success
        self.tentatives_restantes = MAX_TENTATIVES

        # Premier lancement ? Il n'y a pas encore de fichier de mot de passe.
        self.creation = not os.path.exists(AUTH_PATH)
        if not self.creation:
            # On charge le sel et l'empreinte UNE fois. Le vrai mot de passe n'existe
            # nulle part : on ne connaît que son empreinte.
            self.salt, self.empreinte, self.iterations = load_auth()

        self.overlay = ctk.CTkFrame(
            master=master,
            fg_color=t.SIDEBAR,
            corner_radius=0,
        )
        self.overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.overlay.lift()

        # Frame invisible pour centrer / organiser les éléments sans bordure ni fond distinct
        self.frame = ctk.CTkFrame(
            master=self.overlay,
            fg_color="transparent",
            border_width=0,
        )
        self.frame.pack(expand=True)

        self.titre = ctk.CTkLabel(
            self.frame,
            text="Créer un mot de passe" if self.creation else "Accès protégé",
            font=t.font(24, "bold"),
            text_color=t.TEXT,
        )
        self.titre.pack(pady=(0, 6))

        self.sous_titre = ctk.CTkLabel(
            self.frame,
            text=(
                "Premier lancement : choisissez le mot de passe du pannel"
                if self.creation
                else "Entrez le mot de passe pour déverrouiller le pannel"
            ),
            font=t.font(13),
            text_color=t.MUTED,
        )
        self.sous_titre.pack(pady=(0, 18))

        self.entre = ctk.CTkEntry(
            self.frame,
            placeholder_text="Nouveau mot de passe" if self.creation else "Entrez le password",
            show="•",
            width=260,
            font=t.font(13),
            text_color=t.TEXT,
            fg_color=t.BG,
            border_color=t.BORDER,
        )
        self.entre.pack(pady=(0, 12))

        if self.creation:
            # Deuxième champ : une faute de frappe vous enfermerait dehors
            self.confirmation = ctk.CTkEntry(
                self.frame,
                placeholder_text="Confirmez le mot de passe",
                show="•",
                width=260,
                font=t.font(13),
                text_color=t.TEXT,
                fg_color=t.BG,
                border_color=t.BORDER,
            )
            self.confirmation.pack(pady=(0, 12))
            self.entre.bind("<Return>", lambda event: self.confirmation.focus())  # Entrée : champ suivant
            self.confirmation.bind("<Return>", lambda event: self.valider())
        else:
            self.entre.bind("<Return>", lambda event: self.valider())

        self.validate_button = t.primary_button(
            self.frame,
            text="Créer" if self.creation else "Validez",
            command=self.valider,
        )
        self.validate_button.pack(pady=(0, 10))

        self.status_label = ctk.CTkLabel(
            self.frame,
            text="",
            font=t.font(12),
            text_color=t.DANGER,
        )
        self.status_label.pack()

        self.entre.focus()  # le curseur est directement dans le champ

    def valider(self):
        """Appelée par le bouton et la touche Entrée : choisit quoi faire selon le mode."""
        if self.creation:
            self.creer()
        else:
            self.verifier()

    # ── Mode création ──────────────────────────────────────────────────
    def creer(self):
        mdp = self.entre.get()
        if len(mdp) < MIN_LONGUEUR:
            self.status_label.configure(text=f"Au moins {MIN_LONGUEUR} caractères.")
            return
        if mdp != self.confirmation.get():
            self.confirmation.delete(0, "end")
            self.status_label.configure(text="Les deux saisies sont différentes.")
            return
        try:
            save_password(mdp)
        except OSError as e:
            self.status_label.configure(text=f"Enregistrement impossible : {e}")
            return
        self.unlock()   # le mot de passe est créé : on ouvre directement le pannel

    # ── Mode vérification ──────────────────────────────────────────────
    def verifier(self):
        # 1) on hache ce que l'utilisateur vient de taper, avec LE MÊME sel
        saisie = hash_password(self.entre.get(), self.salt, self.iterations)

        # 2) on compare les deux empreintes (compare_digest : comparaison sûre)
        if hmac.compare_digest(saisie, self.empreinte):
            self.unlock()
        else:
            self.tentatives_restantes -= 1
            self.entre.delete(0, "end")
            if self.tentatives_restantes > 0:
                self.status_label.configure(
                    text=f"Mot de passe incorrect ({self.tentatives_restantes} essai(s) restant(s))."
                )
            else:
                self.status_label.configure(text="Trop de tentatives. Fermeture…")
                self.entre.configure(state="disabled")
                self.validate_button.configure(state="disabled")
                self.master.after(1200, self.master.destroy)

    def unlock(self):
        self.overlay.destroy()
        if callable(self.on_success):
            self.on_success()