"""Lock screen shown over the panel: create the password on first launch, then ask for it."""

from collections.abc import Callable

import customtkinter as ctk

from zifbot.panel import theme as t
from zifbot.panel.auth import AuthFileError, PasswordStore, password_problem


class LockScreen(ctk.CTkFrame):
    def __init__(self, master, on_unlocked: Callable[[], None], store: PasswordStore | None = None):
        super().__init__(master, fg_color=t.SIDEBAR, corner_radius=0)
        self.on_unlocked = on_unlocked
        self.store = store or PasswordStore()
        self.creating = not self.store.exists()
        self.countdown_job: str | None = None

        box = ctk.CTkFrame(self, fg_color="transparent")
        box.pack(expand=True)

        ctk.CTkLabel(
            box,
            text="Créer le mot de passe du panneau" if self.creating else "Panneau verrouillé",
            font=t.font(24, "bold"),
            text_color=t.TEXT,
        ).pack(pady=(0, 6))
        ctk.CTkLabel(
            box,
            text=(
                "Premier lancement : choisissez un mot de passe pour ce panneau."
                if self.creating
                else "Entrez le mot de passe pour déverrouiller le panneau."
            ),
            font=t.font(13),
            text_color=t.MUTED,
        ).pack(pady=(0, 18))

        self.password_entry = self._labelled_entry(box, "Mot de passe")
        self.confirmation_entry = self._labelled_entry(box, "Confirmer le mot de passe") if self.creating else None

        if self.confirmation_entry is not None:
            confirmation_entry = self.confirmation_entry
            self.password_entry.bind("<Return>", lambda _event: confirmation_entry.focus())
            confirmation_entry.bind("<Return>", lambda _event: self.submit())
        else:
            self.password_entry.bind("<Return>", lambda _event: self.submit())

        self.submit_button = t.primary_button(
            box, "Créer le mot de passe" if self.creating else "Déverrouiller", self.submit, width=260
        )
        self.submit_button.pack(pady=(6, 10))

        self.error_label = ctk.CTkLabel(box, text="", font=t.font(13), text_color=t.DANGER_TEXT, wraplength=320)
        self.error_label.pack()

    def _labelled_entry(self, parent, label: str) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, font=t.font(13), text_color=t.MUTED, anchor="w").pack(fill="x")
        entry = ctk.CTkEntry(
            parent, show="•", width=260, height=38, font=t.font(14),
            text_color=t.TEXT, fg_color=t.BG, border_color=t.INPUT_BORDER,
        )
        entry.pack(pady=(2, 12))
        return entry

    def show(self) -> None:
        self.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.lift()
        self.password_entry.delete(0, "end")
        self.after(50, self.password_entry.focus)

    def submit(self) -> None:
        if self.creating:
            self._create()
        else:
            self._verify()

    def _create(self) -> None:
        if self.confirmation_entry is None:
            return
        password = self.password_entry.get()
        problem = password_problem(password, self.confirmation_entry.get())
        if problem:
            self.confirmation_entry.delete(0, "end")
            self._error(problem)
            return
        try:
            self.store.create(password)
        except OSError as error:
            self._error(f"Enregistrement impossible : {error}")
            return
        self._unlock()

    def _verify(self) -> None:
        self._error("Vérification…", colour=t.MUTED)
        self.update_idletasks()  # the hash takes a fraction of a second: show that something happens
        try:
            result = self.store.verify(self.password_entry.get())
        except (AuthFileError, OSError) as error:
            self._error(str(error))
            return
        self.password_entry.delete(0, "end")
        if result.unlocked:
            self._unlock()
        elif result.locked_for_seconds:
            self._start_countdown(result.locked_for_seconds)
        else:
            self._error(f"Mot de passe incorrect. Encore {result.attempts_before_lockout} essai(s) avant un blocage.")

    def _start_countdown(self, seconds: int) -> None:
        self.submit_button.configure(state="disabled")
        self.password_entry.configure(state="disabled")
        if seconds <= 0:
            self.submit_button.configure(state="normal")
            self.password_entry.configure(state="normal")
            self._error("")
            self.password_entry.focus()
            return
        self._error(f"Trop d'essais. Réessayez dans {seconds} s.")
        self.countdown_job = self.after(1000, self._start_countdown, seconds - 1)

    def _error(self, text: str, colour: str = t.DANGER_TEXT) -> None:
        self.error_label.configure(text=text, text_color=colour)

    def _unlock(self) -> None:
        if self.countdown_job:
            self.after_cancel(self.countdown_job)
        self.destroy()  # a fresh screen is built on the next lock, in the right mode
        self.on_unlocked()
