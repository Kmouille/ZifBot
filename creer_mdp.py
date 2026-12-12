
import getpass  # comme input(), mais ce que vous tapez ne s'affiche pas

from scripts.Affichage.password_access import AUTH_PATH, save_password


def main():
    mdp = getpass.getpass("Nouveau mot de passe : ")
    if not mdp:
        print("Le mot de passe ne peut pas être vide.")
        return

    # On demande deux fois : une faute de frappe vous enfermerait dehors
    if mdp != getpass.getpass("Confirmez le mot de passe : "):
        print("Les deux saisies sont différentes, rien n'a été enregistré.")
        return

    save_password(mdp)
    print(f"Mot de passe enregistré dans {AUTH_PATH}")


if __name__ == "__main__":
    main()